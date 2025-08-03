from langchain.document_loaders import TextLoader, DirectoryLoader, PyPDFLoader, WebBaseLoader, CSVLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter, CharacterTextSplitter
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import Chroma, FAISS
from langchain.chains import RetrievalQA, RetrievalQAWithSourcesChain
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
import os
from dotenv import load_dotenv
from typing import List, Dict, Any
import chromadb

load_dotenv()

class RAGAgent:
    """Basic RAG (Retrieval-Augmented Generation) Agent"""
    
    def __init__(self, openai_api_key: str = None, knowledge_base_path: str = "./knowledge_base"):
        self.api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.llm = OpenAI(openai_api_key=self.api_key, temperature=0)
        self.chat_model = ChatOpenAI(openai_api_key=self.api_key, temperature=0)
        self.embeddings = OpenAIEmbeddings(openai_api_key=self.api_key)
        self.knowledge_base_path = knowledge_base_path
        self.vectorstore = None
        self.qa_chain = None
    
    def load_documents(self, file_types: List[str] = None):
        """Load documents from knowledge base"""
        if file_types is None:
            file_types = ["txt", "md", "py"]
        
        documents = []
        
        if os.path.isfile(self.knowledge_base_path):
            # Single file
            if self.knowledge_base_path.endswith('.txt'):
                loader = TextLoader(self.knowledge_base_path)
                documents.extend(loader.load())
            elif self.knowledge_base_path.endswith('.pdf'):
                loader = PyPDFLoader(self.knowledge_base_path)
                documents.extend(loader.load())
        else:
            # Directory
            for file_type in file_types:
                try:
                    loader = DirectoryLoader(
                        self.knowledge_base_path,
                        glob=f"**/*.{file_type}",
                        loader_cls=TextLoader,
                        loader_kwargs={'encoding': 'utf-8'}
                    )
                    documents.extend(loader.load())
                except Exception as e:
                    print(f"Warning: Could not load {file_type} files: {e}")
        
        return documents
    
    def split_documents(self, documents, chunk_size: int = 1000, chunk_overlap: int = 200):
        """Split documents into chunks"""
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", " ", ""]
        )
        
        splits = text_splitter.split_documents(documents)
        return splits
    
    def create_vectorstore(self, documents, persist_directory: str = "./chroma_db"):
        """Create vector store from documents"""
        splits = self.split_documents(documents)
        
        if not splits:
            raise ValueError("No documents to process. Check your knowledge base path.")
        
        self.vectorstore = Chroma.from_documents(
            documents=splits,
            embedding=self.embeddings,
            persist_directory=persist_directory
        )
        
        # Persist the vectorstore
        self.vectorstore.persist()
        return self.vectorstore
    
    def load_existing_vectorstore(self, persist_directory: str = "./chroma_db"):
        """Load existing vector store"""
        try:
            self.vectorstore = Chroma(
                persist_directory=persist_directory,
                embedding_function=self.embeddings
            )
            return self.vectorstore
        except Exception as e:
            print(f"Could not load existing vectorstore: {e}")
            return None
    
    def setup_qa_chain(self, chain_type: str = "stuff"):
        """Setup QA chain with retrieval"""
        if not self.vectorstore:
            # Try to load existing vectorstore first
            if not self.load_existing_vectorstore():
                # Create new vectorstore
                documents = self.load_documents()
                self.create_vectorstore(documents)
        
        retriever = self.vectorstore.as_retriever(
            search_type="similarity",
            search_kwargs={"k": 3}
        )
        
        self.qa_chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type=chain_type,
            retriever=retriever,
            return_source_documents=True,
            verbose=True
        )
        
        return self.qa_chain
    
    def query(self, question: str, return_sources: bool = True):
        """Query the knowledge base"""
        if not self.qa_chain:
            self.setup_qa_chain()
        
        result = self.qa_chain({"query": question})
        
        response = {
            "answer": result["result"],
            "question": question
        }
        
        if return_sources and "source_documents" in result:
            response["sources"] = [
                {
                    "content": doc.page_content[:200] + "...",
                    "metadata": doc.metadata
                }
                for doc in result["source_documents"]
            ]
        
        return response
    
    def add_documents(self, new_documents: List[str]):
        """Add new documents to existing vectorstore"""
        if isinstance(new_documents[0], str):
            # Assume these are file paths
            docs = []
            for doc_path in new_documents:
                if doc_path.endswith('.txt'):
                    loader = TextLoader(doc_path)
                elif doc_path.endswith('.pdf'):
                    loader = PyPDFLoader(doc_path)
                else:
                    continue
                docs.extend(loader.load())
        else:
            docs = new_documents
        
        splits = self.split_documents(docs)
        
        if self.vectorstore:
            self.vectorstore.add_documents(splits)
        else:
            self.create_vectorstore(docs)

class AdvancedRAGAgent(RAGAgent):
    """Advanced RAG agent with multiple retrieval strategies"""
    
    def __init__(self, openai_api_key: str = None, knowledge_base_path: str = "./knowledge_base"):
        super().__init__(openai_api_key, knowledge_base_path)
        self.retrieval_strategy = "hybrid"
    
    def create_hybrid_retriever(self, vector_weight: float = 0.7):
        """Create hybrid retriever combining semantic and keyword search"""
        try:
            from langchain.retrievers import BM25Retriever, EnsembleRetriever
            
            documents = self.load_documents()
            splits = self.split_documents(documents)
            
            # Vector retriever
            if not self.vectorstore:
                self.create_vectorstore(documents)
            vector_retriever = self.vectorstore.as_retriever(search_kwargs={"k": 3})
            
            # Keyword retriever (BM25)
            bm25_retriever = BM25Retriever.from_documents(splits)
            bm25_retriever.k = 3
            
            # Ensemble retriever
            ensemble_retriever = EnsembleRetriever(
                retrievers=[vector_retriever, bm25_retriever],
                weights=[vector_weight, 1 - vector_weight]
            )
            
            return ensemble_retriever
            
        except ImportError:
            print("BM25Retriever not available, using vector retrieval only")
            return self.vectorstore.as_retriever(search_kwargs={"k": 3})
    
    def create_mmr_retriever(self, fetch_k: int = 20, lambda_mult: float = 0.7):
        """Create MMR (Maximum Marginal Relevance) retriever"""
        if not self.vectorstore:
            documents = self.load_documents()
            self.create_vectorstore(documents)
        
        return self.vectorstore.as_retriever(
            search_type="mmr",
            search_kwargs={
                "k": 5,
                "fetch_k": fetch_k,
                "lambda_mult": lambda_mult
            }
        )
    
    def setup_advanced_qa_chain(self, retrieval_type: str = "hybrid"):
        """Setup QA chain with advanced retrieval"""
        if retrieval_type == "hybrid":
            retriever = self.create_hybrid_retriever()
        elif retrieval_type == "mmr":
            retriever = self.create_mmr_retriever()
        else:
            retriever = self.vectorstore.as_retriever()
        
        # Use ConversationalRetrievalChain for memory
        try:
            from langchain.chains import ConversationalRetrievalChain
            from langchain.memory import ConversationBufferMemory
            
            memory = ConversationBufferMemory(
                memory_key="chat_history",
                return_messages=True
            )
            
            self.qa_chain = ConversationalRetrievalChain.from_llm(
                llm=self.llm,
                retriever=retriever,
                memory=memory,
                return_source_documents=True,
                verbose=True
            )
        except ImportError:
            # Fallback to basic RetrievalQA
            self.qa_chain = RetrievalQA.from_chain_type(
                llm=self.llm,
                chain_type="stuff",
                retriever=retriever,
                return_source_documents=True
            )
    
    def setup_contextual_compression(self):
        """Setup contextual compression for better retrieval"""
        try:
            from langchain.retrievers import ContextualCompressionRetriever
            from langchain.retrievers.document_compressors import LLMChainExtractor
            
            base_retriever = self.vectorstore.as_retriever()
            compressor = LLMChainExtractor.from_llm(self.llm)
            
            compression_retriever = ContextualCompressionRetriever(
                base_compressor=compressor,
                base_retriever=base_retriever
            )
            
            return compression_retriever
        except ImportError:
            print("Contextual compression not available")
            return self.vectorstore.as_retriever()

class DocumentProcessor:
    """Advanced document processing utilities"""
    
    def __init__(self):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
    
    def process_pdf(self, pdf_path: str):
        """Process PDF documents"""
        try:
            loader = PyPDFLoader(pdf_path)
            pages = loader.load_and_split(self.text_splitter)
            return pages
        except Exception as e:
            print(f"Error processing PDF {pdf_path}: {e}")
            return []
    
    def process_web_content(self, urls: List[str]):
        """Process web content"""
        try:
            loader = WebBaseLoader(urls)
            docs = loader.load()
            splits = self.text_splitter.split_documents(docs)
            return splits
        except Exception as e:
            print(f"Error processing web content: {e}")
            return []
    
    def process_csv_data(self, csv_path: str):
        """Process CSV data"""
        try:
            loader = CSVLoader(csv_path)
            docs = loader.load()
            return docs
        except Exception as e:
            print(f"Error processing CSV {csv_path}: {e}")
            return []
    
    def add_metadata(self, documents, metadata: Dict[str, Any]):
        """Add metadata to documents"""
        for doc in documents:
            doc.metadata.update(metadata)
        return documents
    
    def process_directory(self, directory_path: str, file_extensions: List[str] = None):
        """Process all files in a directory"""
        if file_extensions is None:
            file_extensions = ['.txt', '.md', '.pdf', '.csv']
        
        all_documents = []
        
        for root, dirs, files in os.walk(directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                file_ext = os.path.splitext(file)[1].lower()
                
                if file_ext in file_extensions:
                    try:
                        if file_ext == '.pdf':
                            docs = self.process_pdf(file_path)
                        elif file_ext == '.csv':
                            docs = self.process_csv_data(file_path)
                        else:
                            loader = TextLoader(file_path, encoding='utf-8')
                            docs = loader.load()
                        
                        # Add file metadata
                        docs = self.add_metadata(docs, {
                            "source_file": file_path,
                            "file_type": file_ext,
                            "processed_date": str(os.path.getctime(file_path))
                        })
                        
                        all_documents.extend(docs)
                    except Exception as e:
                        print(f"Error processing {file_path}: {e}")
        
        return all_documents

# Example usage and testing
if __name__ == "__main__":
    print("=== RAG Implementation Examples ===")
    
    # Create sample knowledge base
    os.makedirs("./sample_kb", exist_ok=True)
    
    sample_docs = {
        "ai_basics.txt": """
        Artificial Intelligence (AI) is a branch of computer science that aims to create 
        intelligent machines capable of performing tasks that typically require human intelligence.
        These tasks include learning, reasoning, problem-solving, perception, and language understanding.
        
        Machine Learning is a subset of AI that enables computers to learn and improve from 
        experience without being explicitly programmed. Deep Learning is a subset of machine 
        learning that uses neural networks with multiple layers.
        """,
        "programming.txt": """
        Python is a high-level programming language known for its simplicity and readability.
        It's widely used in AI and machine learning due to its extensive libraries like 
        TensorFlow, PyTorch, and scikit-learn.
        
        Key Python concepts for AI include:
        - Object-oriented programming
        - Data structures (lists, dictionaries, sets)
        - Libraries and modules
        - Exception handling
        """,
        "agents.txt": """
        AI agents are autonomous entities that can perceive their environment and take actions
        to achieve specific goals. Types of agents include:
        
        1. Simple reflex agents
        2. Model-based agents  
        3. Goal-based agents
        4. Utility-based agents
        5. Learning agents
        
        Modern AI agents often use large language models (LLMs) for reasoning and decision-making.
        """
    }
    
    # Create sample documents
    for filename, content in sample_docs.items():
        with open(f"./sample_kb/{filename}", 'w') as f:
            f.write(content)
    
    print("1. Basic RAG Agent Test")
    try:
        rag_agent = RAGAgent(knowledge_base_path="./sample_kb")
        
        # Test queries
        test_queries = [
            "What is artificial intelligence?",
            "What programming language is good for AI?",
            "What are the different types of AI agents?",
            "How does machine learning relate to AI?"
        ]
        
        for query in test_queries:
            print(f"\nQuery: {query}")
            result = rag_agent.query(query)
            print(f"Answer: {result['answer']}")
            if 'sources' in result:
                print(f"Sources: {len(result['sources'])} documents")
    
    except Exception as e:
        print(f"Error with basic RAG agent: {e}")
    
    print("\n2. Advanced RAG Agent Test")
    try:
        advanced_rag = AdvancedRAGAgent(knowledge_base_path="./sample_kb")
        advanced_rag.setup_advanced_qa_chain("mmr")
        
        result = advanced_rag.query("Explain the relationship between AI, ML, and Deep Learning")
        print(f"Advanced Answer: {result['answer']}")
    
    except Exception as e:
        print(f"Error with advanced RAG agent: {e}")
    
    print("\n3. Document Processor Test")
    processor = DocumentProcessor()
    docs = processor.process_directory("./sample_kb")
    print(f"Processed {len(docs)} documents from directory")
    
    for doc in docs:
        print(f"- {doc.metadata.get('source_file', 'Unknown')}: {len(doc.page_content)} chars")
    
    print("\n=== RAG Implementation Complete ===")
    
    # Clean up
    import shutil
    try:
        shutil.rmtree("./sample_kb")
        shutil.rmtree("./chroma_db")
    except:
        pass
