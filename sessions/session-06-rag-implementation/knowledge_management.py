from typing import Dict, List, Any, Optional
import numpy as np
import json
import os
from datetime import datetime
import sqlite3
from dataclasses import dataclass, asdict

# Mock implementations for vector operations without external dependencies
class MockEmbeddings:
    """Mock embeddings for demonstration purposes"""
    
    def __init__(self, dimension: int = 1536):
        self.dimension = dimension
    
    def embed_text(self, text: str) -> List[float]:
        """Generate mock embeddings from text"""
        # Simple hash-based mock embedding
        text_hash = hash(text)
        np.random.seed(abs(text_hash) % (2**31))
        return np.random.normal(0, 1, self.dimension).tolist()
    
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        return [self.embed_text(text) for text in texts]

@dataclass
class Document:
    """Document data structure"""
    page_content: str
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class VectorStore:
    """Simple vector store implementation"""
    
    def __init__(self, embedding_function=None):
        self.embedding_function = embedding_function or MockEmbeddings()
        self.documents: List[Document] = []
        self.embeddings: List[List[float]] = []
        self.db_path = None
    
    def add_documents(self, documents: List[Document]):
        """Add documents to the vector store"""
        for doc in documents:
            self.documents.append(doc)
            embedding = self.embedding_function.embed_text(doc.page_content)
            self.embeddings.append(embedding)
    
    def similarity_search(self, query: str, k: int = 3) -> List[Document]:
        """Search for similar documents"""
        query_embedding = self.embedding_function.embed_text(query)
        
        # Calculate cosine similarity
        similarities = []
        for i, doc_embedding in enumerate(self.embeddings):
            similarity = self._cosine_similarity(query_embedding, doc_embedding)
            similarities.append((similarity, i))
        
        # Sort by similarity and return top k
        similarities.sort(reverse=True)
        results = []
        for sim, idx in similarities[:k]:
            results.append(self.documents[idx])
        
        return results
    
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        vec1_np = np.array(vec1)
        vec2_np = np.array(vec2)
        
        dot_product = np.dot(vec1_np, vec2_np)
        norm1 = np.linalg.norm(vec1_np)
        norm2 = np.linalg.norm(vec2_np)
        
        if norm1 == 0 or norm2 == 0:
            return 0
        
        return dot_product / (norm1 * norm2)
    
    def save_to_disk(self, db_path: str):
        """Save vector store to disk"""
        self.db_path = db_path
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY,
                content TEXT,
                metadata TEXT,
                embedding TEXT
            )
        ''')
        
        # Insert documents
        for doc, embedding in zip(self.documents, self.embeddings):
            cursor.execute('''
                INSERT INTO documents (content, metadata, embedding)
                VALUES (?, ?, ?)
            ''', (
                doc.page_content,
                json.dumps(doc.metadata),
                json.dumps(embedding)
            ))
        
        conn.commit()
        conn.close()
    
    def load_from_disk(self, db_path: str):
        """Load vector store from disk"""
        self.db_path = db_path
        if not os.path.exists(db_path):
            return
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT content, metadata, embedding FROM documents')
        rows = cursor.fetchall()
        
        self.documents = []
        self.embeddings = []
        
        for content, metadata_str, embedding_str in rows:
            doc = Document(
                page_content=content,
                metadata=json.loads(metadata_str)
            )
            self.documents.append(doc)
            self.embeddings.append(json.loads(embedding_str))
        
        conn.close()

class TextSplitter:
    """Text splitter for chunking documents"""
    
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
    
    def split_text(self, text: str) -> List[str]:
        """Split text into chunks"""
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + self.chunk_size
            chunk = text[start:end]
            chunks.append(chunk)
            start = end - self.chunk_overlap
            
            if start >= len(text):
                break
        
        return chunks
    
    def split_documents(self, documents: List[Document]) -> List[Document]:
        """Split documents into smaller chunks"""
        split_docs = []
        
        for doc in documents:
            chunks = self.split_text(doc.page_content)
            for i, chunk in enumerate(chunks):
                new_metadata = doc.metadata.copy()
                new_metadata['chunk_id'] = i
                new_metadata['total_chunks'] = len(chunks)
                
                split_docs.append(Document(
                    page_content=chunk,
                    metadata=new_metadata
                ))
        
        return split_docs

class KnowledgeBase:
    """Knowledge base management system"""
    
    def __init__(self, kb_path: str = "./knowledge_base"):
        self.kb_path = kb_path
        self.vector_store = VectorStore()
        self.text_splitter = TextSplitter()
        self.documents_metadata = {}
        
        # Create knowledge base directory
        os.makedirs(kb_path, exist_ok=True)
    
    def add_text_document(self, content: str, metadata: Dict[str, Any] = None):
        """Add a text document to the knowledge base"""
        if metadata is None:
            metadata = {}
        
        doc = Document(page_content=content, metadata=metadata)
        split_docs = self.text_splitter.split_documents([doc])
        self.vector_store.add_documents(split_docs)
        
        # Store document metadata
        doc_id = metadata.get('doc_id', f"doc_{len(self.documents_metadata)}")
        self.documents_metadata[doc_id] = {
            "added_date": datetime.now().isoformat(),
            "content_length": len(content),
            "metadata": metadata
        }
    
    def add_file(self, file_path: str, metadata: Dict[str, Any] = None):
        """Add a file to the knowledge base"""
        if metadata is None:
            metadata = {}
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            metadata.update({
                "source_file": file_path,
                "file_size": os.path.getsize(file_path),
                "doc_id": os.path.basename(file_path)
            })
            
            self.add_text_document(content, metadata)
            
        except Exception as e:
            print(f"Error adding file {file_path}: {e}")
    
    def add_directory(self, directory_path: str, file_extensions: List[str] = None):
        """Add all files from a directory"""
        if file_extensions is None:
            file_extensions = ['.txt', '.md', '.py', '.json']
        
        for root, dirs, files in os.walk(directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                file_ext = os.path.splitext(file)[1].lower()
                
                if file_ext in file_extensions:
                    self.add_file(file_path)
    
    def search(self, query: str, k: int = 3) -> List[Dict[str, Any]]:
        """Search the knowledge base"""
        documents = self.vector_store.similarity_search(query, k)
        
        results = []
        for doc in documents:
            results.append({
                "content": doc.page_content,
                "metadata": doc.metadata,
                "relevance_summary": f"Content related to: {query[:50]}..."
            })
        
        return results
    
    def save(self, db_path: str = None):
        """Save knowledge base to disk"""
        if db_path is None:
            db_path = os.path.join(self.kb_path, "vector_store.db")
        
        self.vector_store.save_to_disk(db_path)
        
        # Save metadata
        metadata_path = os.path.join(self.kb_path, "metadata.json")
        with open(metadata_path, 'w') as f:
            json.dump(self.documents_metadata, f, indent=2)
    
    def load(self, db_path: str = None):
        """Load knowledge base from disk"""
        if db_path is None:
            db_path = os.path.join(self.kb_path, "vector_store.db")
        
        self.vector_store.load_from_disk(db_path)
        
        # Load metadata
        metadata_path = os.path.join(self.kb_path, "metadata.json")
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                self.documents_metadata = json.load(f)

class SimpleRAGSystem:
    """Simple RAG system without external LLM dependencies"""
    
    def __init__(self, knowledge_base: KnowledgeBase):
        self.knowledge_base = knowledge_base
    
    def answer_question(self, question: str, k: int = 3) -> Dict[str, Any]:
        """Answer a question using the knowledge base"""
        # Retrieve relevant documents
        search_results = self.knowledge_base.search(question, k)
        
        if not search_results:
            return {
                "answer": "I don't have enough information to answer this question.",
                "sources": [],
                "confidence": 0.0
            }
        
        # Combine retrieved content
        context_parts = []
        sources = []
        
        for result in search_results:
            context_parts.append(result["content"])
            sources.append({
                "content_preview": result["content"][:100] + "...",
                "metadata": result["metadata"]
            })
        
        context = "\n\n".join(context_parts)
        
        # Simple answer generation (in production, use an LLM)
        answer = self._generate_simple_answer(question, context)
        
        return {
            "answer": answer,
            "sources": sources,
            "context_used": context[:500] + "...",
            "confidence": min(len(search_results) / k, 1.0)
        }
    
    def _generate_simple_answer(self, question: str, context: str) -> str:
        """Generate a simple answer from context"""
        # This is a mock implementation
        # In production, you would use an LLM like OpenAI GPT
        
        question_lower = question.lower()
        context_lower = context.lower()
        
        # Simple keyword matching and response generation
        if "what is" in question_lower:
            # Look for definitions
            sentences = context.split('.')
            for sentence in sentences:
                if any(word in sentence.lower() for word in ["is", "are", "definition", "means"]):
                    return sentence.strip() + "."
        
        elif "how" in question_lower:
            # Look for process descriptions
            sentences = context.split('.')
            for sentence in sentences:
                if any(word in sentence.lower() for word in ["process", "steps", "method", "way"]):
                    return sentence.strip() + "."
        
        elif "why" in question_lower:
            # Look for explanations
            sentences = context.split('.')
            for sentence in sentences:
                if any(word in sentence.lower() for word in ["because", "reason", "due to", "since"]):
                    return sentence.strip() + "."
        
        # Default response
        first_relevant_sentence = context.split('.')[0]
        return f"Based on the available information: {first_relevant_sentence.strip()}."

# Example usage and demonstration
if __name__ == "__main__":
    print("=== Knowledge Management & RAG Examples ===")
    
    # Create knowledge base
    kb = KnowledgeBase("./demo_kb")
    
    # Add sample documents
    sample_docs = {
        "ai_overview.txt": """
        Artificial Intelligence (AI) is a field of computer science focused on creating 
        systems that can perform tasks typically requiring human intelligence. These tasks 
        include learning, reasoning, problem-solving, perception, and language understanding.
        
        AI systems are built using various techniques including machine learning, deep learning,
        natural language processing, and computer vision. Modern AI applications range from
        virtual assistants to autonomous vehicles.
        """,
        
        "machine_learning.txt": """
        Machine Learning is a subset of AI that enables computers to learn and make decisions
        from data without being explicitly programmed for every scenario. There are three main
        types of machine learning:
        
        1. Supervised Learning - Learning from labeled examples
        2. Unsupervised Learning - Finding patterns in unlabeled data  
        3. Reinforcement Learning - Learning through trial and error with rewards
        
        Popular machine learning algorithms include decision trees, neural networks, and
        support vector machines.
        """,
        
        "neural_networks.txt": """
        Neural Networks are computing systems inspired by biological neural networks.
        They consist of interconnected nodes (neurons) organized in layers. Deep learning
        uses neural networks with many layers (deep networks) to learn complex patterns.
        
        Key components of neural networks include:
        - Input layer: Receives data
        - Hidden layers: Process information
        - Output layer: Produces results
        - Weights and biases: Parameters that are learned during training
        
        Neural networks are particularly effective for image recognition, natural language
        processing, and speech recognition tasks.
        """
    }
    
    print("1. Building Knowledge Base")
    for filename, content in sample_docs.items():
        kb.add_text_document(content, {"source": filename, "topic": "AI"})
    
    print(f"Added {len(sample_docs)} documents to knowledge base")
    
    # Save knowledge base
    kb.save()
    print("Knowledge base saved to disk")
    
    # Create RAG system
    rag_system = SimpleRAGSystem(kb)
    
    print("\n2. Testing RAG System")
    test_questions = [
        "What is artificial intelligence?",
        "What are the types of machine learning?",
        "How do neural networks work?",
        "What is deep learning?",
        "What applications use AI?"
    ]
    
    for question in test_questions:
        print(f"\nQuestion: {question}")
        result = rag_system.answer_question(question)
        print(f"Answer: {result['answer']}")
        print(f"Confidence: {result['confidence']:.2f}")
        print(f"Sources: {len(result['sources'])} documents used")
    
    print("\n3. Knowledge Base Statistics")
    print(f"Total documents in metadata: {len(kb.documents_metadata)}")
    print(f"Total document chunks: {len(kb.vector_store.documents)}")
    
    # Test search functionality
    print("\n4. Direct Search Test")
    search_results = kb.search("neural networks", k=2)
    for i, result in enumerate(search_results):
        print(f"Result {i+1}: {result['content'][:100]}...")
    
    print("\n5. Loading Saved Knowledge Base")
    # Test loading
    new_kb = KnowledgeBase("./demo_kb")
    new_kb.load()
    print(f"Loaded KB with {len(new_kb.vector_store.documents)} chunks")
    
    # Clean up
    import shutil
    try:
        shutil.rmtree("./demo_kb")
    except:
        pass
    
    print("\n=== Knowledge Management Demo Complete ===")
