from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain, SimpleSequentialChain
from langchain.memory import ConversationBufferMemory
import os
from dotenv import load_dotenv

load_dotenv()

class LangChainAgent:
    """Basic LangChain agent implementation"""
    
    def __init__(self, openai_api_key: str = None):
        self.api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.llm = OpenAI(
            openai_api_key=self.api_key,
            temperature=0.7,
            max_tokens=1000
        )
        self.chat_model = ChatOpenAI(
            openai_api_key=self.api_key,
            temperature=0.7,
            model_name="gpt-3.5-turbo"
        )
        self.memory = ConversationBufferMemory()
    
    def create_simple_chain(self):
        """Create a simple LLM chain"""
        template = """
        You are a helpful AI assistant. Answer the following question clearly and concisely.
        
        Question: {question}
        
        Answer:"""
        
        prompt = PromptTemplate(
            input_variables=["question"],
            template=template
        )
        
        return LLMChain(llm=self.llm, prompt=prompt)
    
    def create_sequential_chain(self):
        """Create a sequential chain for multi-step processing"""
        # First chain: Generate summary
        summary_template = """
        Summarize the following text in one sentence:
        Text: {text}
        Summary:"""
        
        summary_prompt = PromptTemplate(
            input_variables=["text"],
            template=summary_template
        )
        summary_chain = LLMChain(llm=self.llm, prompt=summary_prompt, output_key="summary")
        
        # Second chain: Generate action items
        action_template = """
        Based on this summary, generate 3 action items:
        Summary: {summary}
        Action Items:"""
        
        action_prompt = PromptTemplate(
            input_variables=["summary"],
            template=action_template
        )
        action_chain = LLMChain(llm=self.llm, prompt=action_prompt, output_key="action_items")
        
        # Combine chains
        return SimpleSequentialChain(
            chains=[summary_chain, action_chain],
            verbose=True
        )
    
    def create_conversational_chain(self):
        """Create a conversational chain with memory"""
        from langchain.chains import ConversationChain
        
        template = """
        The following is a friendly conversation between a human and an AI. 
        The AI is talkative and provides lots of specific details from its context.
        
        Current conversation:
        {history}
        Human: {input}
        AI:"""
        
        prompt = PromptTemplate(
            input_variables=["history", "input"],
            template=template
        )
        
        return ConversationChain(
            llm=self.llm,
            memory=self.memory,
            prompt=prompt,
            verbose=True
        )
    
    def create_conditional_chain(self):
        """Create a chain with conditional logic"""
        from langchain.chains.router import MultiPromptChain
        from langchain.chains.router.llm_router import LLMRouterChain, RouterOutputParser
        from langchain.chains.router.multi_prompt_prompt import MULTI_PROMPT_ROUTER_TEMPLATE
        
        # Define different prompt templates for different types of questions
        physics_template = """You are a physics expert. Answer the physics question below:
        {input}"""
        
        math_template = """You are a mathematics expert. Solve the math problem below:
        {input}"""
        
        general_template = """You are a helpful assistant. Answer the general question below:
        {input}"""
        
        # Create prompt info
        prompt_infos = [
            {
                "name": "physics",
                "description": "Good for answering physics questions",
                "prompt_template": physics_template
            },
            {
                "name": "math", 
                "description": "Good for solving math problems",
                "prompt_template": math_template
            },
            {
                "name": "general",
                "description": "Good for general questions",
                "prompt_template": general_template
            }
        ]
        
        destination_chains = {}
        for p_info in prompt_infos:
            name = p_info["name"]
            prompt_template = p_info["prompt_template"]
            prompt = PromptTemplate(template=prompt_template, input_variables=["input"])
            chain = LLMChain(llm=self.llm, prompt=prompt)
            destination_chains[name] = chain
        
        default_chain = ConversationChain(llm=self.llm, output_key="text")
        
        destinations = [f"{p['name']}: {p['description']}" for p in prompt_infos]
        destinations_str = "\n".join(destinations)
        router_template = MULTI_PROMPT_ROUTER_TEMPLATE.format(destinations=destinations_str)
        router_prompt = PromptTemplate(
            template=router_template,
            input_variables=["input"],
            output_parser=RouterOutputParser(),
        )
        router_chain = LLMRouterChain.from_llm(self.llm, router_prompt)
        
        chain = MultiPromptChain(
            router_chain=router_chain,
            destination_chains=destination_chains,
            default_chain=default_chain,
            verbose=True
        )
        
        return chain

class AdvancedLangChainAgent:
    """Advanced LangChain agent with complex chains"""
    
    def __init__(self, openai_api_key: str = None):
        self.api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.llm = OpenAI(openai_api_key=self.api_key, temperature=0.3)
        self.chat_model = ChatOpenAI(openai_api_key=self.api_key)
    
    def create_transform_chain(self):
        """Create a chain that transforms data"""
        from langchain.chains import TransformChain
        
        def transform_func(inputs: dict) -> dict:
            text = inputs["text"]
            # Example transformation: count words and characters
            word_count = len(text.split())
            char_count = len(text)
            
            return {
                "transformed_text": f"Text Analysis:\nWords: {word_count}\nCharacters: {char_count}\nOriginal: {text}"
            }
        
        transform_chain = TransformChain(
            input_variables=["text"],
            output_variables=["transformed_text"],
            transform=transform_func
        )
        
        # Combine with LLM chain
        template = """
        Analyze the following text statistics and provide insights:
        
        {transformed_text}
        
        Insights:"""
        
        prompt = PromptTemplate(
            input_variables=["transformed_text"],
            template=template
        )
        
        llm_chain = LLMChain(llm=self.llm, prompt=prompt)
        
        # Create sequential chain
        overall_chain = SimpleSequentialChain(
            chains=[transform_chain, llm_chain],
            verbose=True
        )
        
        return overall_chain
    
    def create_map_reduce_chain(self):
        """Create a map-reduce chain for document processing"""
        from langchain.chains.mapreduce import MapReduceChain
        from langchain.text_splitter import CharacterTextSplitter
        from langchain.chains.combine_documents.map_reduce import MapReduceDocumentsChain
        from langchain.chains.combine_documents.stuff import StuffDocumentsChain
        from langchain.chains import ReduceDocumentsChain
        from langchain.schema import Document
        
        # Map chain
        map_template = """The following is a section of a document:
        {docs}
        
        Based on this section, identify the main points:
        Main Points:"""
        
        map_prompt = PromptTemplate.from_template(map_template)
        map_chain = LLMChain(llm=self.llm, prompt=map_prompt)
        
        # Reduce chain
        reduce_template = """The following are main points extracted from different sections of a document:
        {doc_summaries}
        
        Combine these into a final comprehensive summary:
        Final Summary:"""
        
        reduce_prompt = PromptTemplate.from_template(reduce_template)
        reduce_chain = LLMChain(llm=self.llm, prompt=reduce_prompt)
        
        # Combine documents chain
        combine_documents_chain = StuffDocumentsChain(
            llm_chain=reduce_chain,
            document_variable_name="doc_summaries"
        )
        
        # Reduce documents chain
        reduce_documents_chain = ReduceDocumentsChain(
            combine_documents_chain=combine_documents_chain,
            collapse_documents_chain=combine_documents_chain,
            token_max=4000,
        )
        
        # Map reduce chain
        map_reduce_chain = MapReduceDocumentsChain(
            llm_chain=map_chain,
            reduce_documents_chain=reduce_documents_chain,
            document_variable_name="docs",
            return_intermediate_steps=False,
        )
        
        return map_reduce_chain
    
    def create_custom_chain(self):
        """Create a custom chain with multiple steps"""
        from langchain.schema import BaseOutputParser
        
        class CommaSeparatedListOutputParser(BaseOutputParser):
            """Parse the output of an LLM call to a comma-separated list."""
            
            def parse(self, text: str):
                """Parse the output of an LLM call."""
                return text.strip().split(", ")
        
        template = """You are a helpful assistant who generates comma separated lists.
        A user will pass in a category, and you should generate 5 objects in that category in a comma separated list.
        ONLY return a comma separated list, and nothing more.
        
        Category: {subject}
        Objects:"""
        
        prompt = PromptTemplate(
            template=template,
            input_variables=["subject"],
            output_parser=CommaSeparatedListOutputParser()
        )
        
        chain = LLMChain(llm=self.llm, prompt=prompt)
        return chain

# Example usage and testing
if __name__ == "__main__":
    print("=== LangChain Agent Examples ===")
    
    # Create basic agent
    agent = LangChainAgent()
    
    print("\n1. Simple Chain Example")
    simple_chain = agent.create_simple_chain()
    result = simple_chain.run("What is artificial intelligence?")
    print(f"Result: {result}")
    
    print("\n2. Sequential Chain Example")
    sequential_chain = agent.create_sequential_chain()
    long_text = """
    Artificial Intelligence (AI) is transforming industries worldwide. 
    Machine learning algorithms are becoming more sophisticated, enabling 
    computers to learn from data without explicit programming. Deep learning, 
    a subset of machine learning, uses neural networks to process complex 
    patterns in data. Natural language processing allows machines to understand 
    and generate human language. Computer vision enables machines to interpret 
    visual information. The applications of AI span across healthcare, finance, 
    transportation, and entertainment sectors.
    """
    
    try:
        result = sequential_chain.run(long_text)
        print(f"Action Items: {result}")
    except Exception as e:
        print(f"Error in sequential chain: {e}")
    
    print("\n3. Conversational Chain Example")
    conv_chain = agent.create_conversational_chain()
    
    # Simulate conversation
    response1 = conv_chain.predict(input="Hi, my name is Alice and I work in AI research.")
    print(f"AI: {response1}")
    
    response2 = conv_chain.predict(input="What did I tell you about my work?")
    print(f"AI: {response2}")
    
    print("\n4. Advanced Chain Examples")
    advanced_agent = AdvancedLangChainAgent()
    
    # Transform chain
    transform_chain = advanced_agent.create_transform_chain()
    transform_result = transform_chain.run("This is a sample text for analysis and transformation.")
    print(f"Transform result: {transform_result}")
    
    # Custom chain with output parser
    custom_chain = advanced_agent.create_custom_chain()
    list_result = custom_chain.run("programming languages")
    print(f"Generated list: {list_result}")
    
    print("\n=== LangChain Integration Complete ===")
