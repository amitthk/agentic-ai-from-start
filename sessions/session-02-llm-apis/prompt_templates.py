from typing import Dict, List, Any
from datetime import datetime

class PromptTemplates:
    """Collection of reusable prompt templates for common agent tasks"""
    
    @staticmethod
    def task_execution_template(task: str, context: str, constraints: str = "") -> str:
        """Template for general task execution"""
        template = f"""
TASK: {task}

CONTEXT: {context}

CONSTRAINTS: {constraints if constraints else "None specified"}

INSTRUCTIONS:
1. Analyze the task and context carefully
2. Consider any constraints mentioned
3. Provide a clear, actionable response
4. Explain your reasoning if necessary

RESPONSE:
"""
        return template
    
    @staticmethod
    def code_review_template(code: str, language: str, focus_areas: List[str] = None) -> str:
        """Template for code review tasks"""
        focus = focus_areas or ["functionality", "performance", "readability", "security"]
        focus_text = ", ".join(focus)
        
        return f"""
Please review the following {language} code:

```{language}
{code}
```

Focus on: {focus_text}

Provide feedback in this format:
1. STRENGTHS: What the code does well
2. ISSUES: Problems or concerns identified
3. SUGGESTIONS: Specific improvements
4. SECURITY: Any security considerations
5. OVERALL RATING: Score from 1-10 with brief explanation

Review:
"""
    
    @staticmethod
    def research_template(topic: str, scope: str, sources: List[str] = None) -> str:
        """Template for research tasks"""
        sources_text = f"Focus on these sources: {', '.join(sources)}" if sources else "Use reliable sources"
        
        return f"""
RESEARCH TASK: {topic}

SCOPE: {scope}

SOURCE GUIDANCE: {sources_text}

Please provide a comprehensive research summary including:

1. EXECUTIVE SUMMARY (2-3 sentences)

2. KEY FINDINGS (3-5 main points)

3. DETAILED ANALYSIS
   - Current state
   - Trends and developments
   - Challenges and opportunities

4. IMPLICATIONS
   - Practical applications
   - Future outlook

5. SOURCES AND REFERENCES

Research Summary:
"""
    
    @staticmethod
    def problem_solving_template(problem: str, constraints: List[str] = None) -> str:
        """Template for structured problem solving"""
        constraints_text = f"Constraints: {', '.join(constraints)}" if constraints else ""
        
        return f"""
PROBLEM: {problem}

{constraints_text}

Please solve this problem using the following structure:

1. PROBLEM UNDERSTANDING
   - Restate the problem in your own words
   - Identify key variables and unknowns

2. APPROACH ANALYSIS
   - What methods could be used?
   - What are the pros/cons of each approach?

3. SOLUTION DEVELOPMENT
   - Step-by-step solution process
   - Show your work and reasoning

4. VERIFICATION
   - Check your solution
   - Consider edge cases

5. ALTERNATIVE APPROACHES
   - Are there other ways to solve this?

Solution:
"""
    
    @staticmethod
    def decision_making_template(decision: str, options: List[str], criteria: List[str]) -> str:
        """Template for decision-making scenarios"""
        options_text = "\n".join([f"- {option}" for option in options])
        criteria_text = "\n".join([f"- {criterion}" for criterion in criteria])
        
        return f"""
DECISION TO MAKE: {decision}

OPTIONS:
{options_text}

EVALUATION CRITERIA:
{criteria_text}

Please provide a structured decision analysis:

1. CRITERIA ANALYSIS
   - Define what each criterion means
   - Assign relative importance (1-10 scale)

2. OPTION EVALUATION
   For each option, score against each criterion:
   {chr(10).join([f"   {option}: [Score and justification]" for option in options])}

3. WEIGHTED ANALYSIS
   - Calculate weighted scores
   - Show methodology

4. RECOMMENDATION
   - Preferred option with reasoning
   - Risk assessment
   - Implementation considerations

Decision Analysis:
"""
    
    @staticmethod
    def creative_writing_template(genre: str, theme: str, constraints: Dict[str, Any]) -> str:
        """Template for creative writing tasks"""
        constraints_text = "\n".join([f"- {k}: {v}" for k, v in constraints.items()])
        
        return f"""
CREATIVE WRITING TASK

GENRE: {genre}
THEME: {theme}

CONSTRAINTS:
{constraints_text}

GUIDELINES:
1. Maintain consistency with the genre
2. Incorporate the theme meaningfully
3. Respect all constraints
4. Focus on engaging storytelling
5. Use vivid, descriptive language

Create your {genre} piece:
"""
    
    @staticmethod
    def data_analysis_template(dataset_description: str, questions: List[str], output_format: str = "report") -> str:
        """Template for data analysis tasks"""
        questions_text = "\n".join([f"{i+1}. {q}" for i, q in enumerate(questions)])
        
        return f"""
DATA ANALYSIS TASK

DATASET: {dataset_description}

ANALYSIS QUESTIONS:
{questions_text}

OUTPUT FORMAT: {output_format}

Please provide a comprehensive analysis including:

1. DATA OVERVIEW
   - Key characteristics of the dataset
   - Data quality assessment
   - Relevant context

2. METHODOLOGY
   - Analytical approach used
   - Tools and techniques applied
   - Assumptions made

3. FINDINGS
   Answer each question with:
   - Direct answer
   - Supporting evidence
   - Statistical significance (if applicable)
   - Confidence level

4. INSIGHTS
   - Patterns and trends identified
   - Unexpected findings
   - Correlations and relationships

5. RECOMMENDATIONS
   - Actionable insights
   - Next steps for further analysis
   - Limitations and caveats

Analysis Report:
"""

class ConversationalTemplates:
    """Templates for conversational AI interactions"""
    
    @staticmethod
    def customer_service_template(customer_issue: str, context: str) -> str:
        """Template for customer service interactions"""
        return f"""
You are a helpful customer service representative. A customer has contacted you with the following issue:

CUSTOMER ISSUE: {customer_issue}

CONTEXT: {context}

Please respond professionally and helpfully:

1. Acknowledge the customer's concern
2. Ask clarifying questions if needed
3. Provide a solution or next steps
4. Ensure customer satisfaction

Your response should be:
- Empathetic and understanding
- Clear and actionable
- Professional but friendly
- Solution-focused

Response:
"""
    
    @staticmethod
    def educational_template(topic: str, level: str, learning_objectives: List[str]) -> str:
        """Template for educational content"""
        objectives_text = "\n".join([f"- {obj}" for obj in learning_objectives])
        
        return f"""
EDUCATIONAL CONTENT CREATION

TOPIC: {topic}
LEVEL: {level}

LEARNING OBJECTIVES:
{objectives_text}

Create educational content that:

1. INTRODUCTION
   - Hook to grab attention
   - Clear topic introduction
   - Learning objectives overview

2. MAIN CONTENT
   - Structured information delivery
   - Examples and illustrations
   - Interactive elements where appropriate

3. PRACTICE/APPLICATION
   - Exercises or questions
   - Real-world applications
   - Check for understanding

4. SUMMARY
   - Key takeaways
   - Next steps for learning

Educational Content:
"""

# Example usage
if __name__ == "__main__":
    print("=== Task Execution Template ===")
    task_prompt = PromptTemplates.task_execution_template(
        task="Create a project timeline",
        context="Building an AI chatbot for customer service",
        constraints="3-month deadline, team of 4 developers"
    )
    print(task_prompt)
    
    print("\n=== Code Review Template ===")
    code_review = PromptTemplates.code_review_template(
        code="def add_numbers(a, b):\n    return a + b",
        language="python",
        focus_areas=["functionality", "error handling", "documentation"]
    )
    print(code_review)
    
    print("\n=== Decision Making Template ===")
    decision_prompt = PromptTemplates.decision_making_template(
        decision="Choose a database for the AI agent project",
        options=["PostgreSQL", "MongoDB", "Redis"],
        criteria=["Performance", "Scalability", "Ease of use", "Cost"]
    )
    print(decision_prompt)
    
    print("\n=== Customer Service Template ===")
    cs_prompt = ConversationalTemplates.customer_service_template(
        customer_issue="AI agent is giving incorrect responses",
        context="Customer is using our chatbot for technical support"
    )
    print(cs_prompt)
