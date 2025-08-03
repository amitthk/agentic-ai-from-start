from typing import List, Dict, Any
import json

class AdvancedPrompts:
    @staticmethod
    def chain_of_thought_prompt(problem: str) -> str:
        """Chain of thought prompting for complex reasoning"""
        return f"""
Let's think about this step by step:

Problem: {problem}

Step 1: Identify the key components
Step 2: Analyze relationships
Step 3: Apply logical reasoning
Step 4: Draw conclusions

Please work through each step carefully.
"""
    
    @staticmethod
    def role_based_prompt(role: str, task: str, constraints: str = "") -> List[Dict]:
        """Create role-based prompts"""
        system_message = f"You are a {role}. {constraints}"
        return [
            {"role": "system", "content": system_message},
            {"role": "user", "content": task}
        ]
    
    @staticmethod
    def few_shot_prompt(examples: List[Dict], new_input: str) -> str:
        """Few-shot learning prompt"""
        prompt = "Here are some examples:\n\n"
        for i, example in enumerate(examples, 1):
            prompt += f"Example {i}:\nInput: {example['input']}\nOutput: {example['output']}\n\n"
        prompt += f"Now, given this input: {new_input}\nOutput:"
        return prompt
    
    @staticmethod
    def reasoning_prompt(question: str, context: str = "") -> str:
        """Structured reasoning prompt"""
        prompt = f"""
Given the following context: {context}

Question: {question}

Please provide your answer using this structure:
1. Understanding: Restate what you understand from the question
2. Analysis: Break down the key factors to consider
3. Reasoning: Work through your logical reasoning
4. Conclusion: Provide your final answer

Your response:
"""
        return prompt
    
    @staticmethod
    def critique_and_improve_prompt(initial_response: str, task: str) -> str:
        """Prompt for self-critique and improvement"""
        return f"""
Original task: {task}
Initial response: {initial_response}

Please critique the initial response and provide an improved version:

1. What are the strengths of the initial response?
2. What are the weaknesses or areas for improvement?
3. Provide an improved response that addresses these issues:

Improved response:
"""
    
    @staticmethod
    def structured_analysis_prompt(topic: str, aspects: List[str]) -> str:
        """Create a structured analysis prompt"""
        aspects_list = "\n".join([f"- {aspect}" for aspect in aspects])
        
        return f"""
Please provide a comprehensive analysis of: {topic}

Analyze the following aspects:
{aspects_list}

For each aspect, provide:
- Current state/situation
- Key challenges or opportunities
- Recommendations or insights

Format your response clearly with headings for each aspect.
"""
    
    @staticmethod
    def creative_prompt_with_constraints(task: str, constraints: List[str]) -> str:
        """Creative prompt with specific constraints"""
        constraints_text = "\n".join([f"- {constraint}" for constraint in constraints])
        
        return f"""
Creative Task: {task}

Please complete this task while adhering to the following constraints:
{constraints_text}

Be creative and innovative while staying within these boundaries.
"""

class PromptValidator:
    """Utility class to validate and improve prompts"""
    
    @staticmethod
    def validate_prompt_structure(prompt: str) -> Dict[str, Any]:
        """Validate the structure of a prompt"""
        validation_result = {
            "is_valid": True,
            "issues": [],
            "suggestions": []
        }
        
        # Check length
        if len(prompt) < 10:
            validation_result["issues"].append("Prompt is too short")
            validation_result["is_valid"] = False
        
        if len(prompt) > 4000:
            validation_result["issues"].append("Prompt might be too long for some models")
            validation_result["suggestions"].append("Consider breaking into smaller prompts")
        
        # Check for clarity
        if "?" not in prompt and ":" not in prompt:
            validation_result["suggestions"].append("Consider adding clear questions or instructions")
        
        # Check for context
        if len(prompt.split()) < 5:
            validation_result["suggestions"].append("Consider providing more context")
        
        return validation_result
    
    @staticmethod
    def suggest_improvements(prompt: str) -> List[str]:
        """Suggest improvements for a prompt"""
        suggestions = []
        
        if "please" not in prompt.lower():
            suggestions.append("Add polite language ('please', 'kindly')")
        
        if prompt.count("?") == 0:
            suggestions.append("Consider adding specific questions")
        
        if "step by step" not in prompt.lower() and "think" not in prompt.lower():
            suggestions.append("Consider asking for step-by-step reasoning")
        
        if "example" not in prompt.lower():
            suggestions.append("Consider providing examples for clarity")
        
        return suggestions

# Example usage and testing
if __name__ == "__main__":
    print("=== Chain of Thought Example ===")
    cot_prompt = AdvancedPrompts.chain_of_thought_prompt(
        "How can AI agents improve customer service?"
    )
    print(cot_prompt)
    
    print("\n=== Role-based Prompt Example ===")
    role_prompt = AdvancedPrompts.role_based_prompt(
        role="senior software architect",
        task="Design a scalable AI agent system",
        constraints="Focus on microservices and cloud deployment"
    )
    print(f"System: {role_prompt[0]['content']}")
    print(f"User: {role_prompt[1]['content']}")
    
    print("\n=== Few-shot Example ===")
    examples = [
        {"input": "Hello", "output": "Greeting detected"},
        {"input": "Goodbye", "output": "Farewell detected"},
        {"input": "Thank you", "output": "Gratitude detected"}
    ]
    few_shot_prompt = AdvancedPrompts.few_shot_prompt(examples, "See you later")
    print(few_shot_prompt)
    
    print("\n=== Structured Analysis Example ===")
    analysis_prompt = AdvancedPrompts.structured_analysis_prompt(
        "AI Agent Security",
        ["Authentication", "Data Privacy", "Prompt Injection", "Rate Limiting"]
    )
    print(analysis_prompt)
    
    print("\n=== Prompt Validation Example ===")
    test_prompt = "Explain AI"
    validation = PromptValidator.validate_prompt_structure(test_prompt)
    print(f"Validation result: {validation}")
    
    improvements = PromptValidator.suggest_improvements(test_prompt)
    print(f"Suggested improvements: {improvements}")
