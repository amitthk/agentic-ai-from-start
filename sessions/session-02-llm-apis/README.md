# Session 2: LLM APIs & Prompt Engineering

## Session Introduction

Large Language Models are the brain of modern AI agents. This session teaches you how to effectively communicate with and control LLMs through strategic prompt engineering and API integration patterns.

You'll learn to move beyond basic completions to structured, reliable interactions that work consistently in production. We'll cover the OpenAI API in depth, explore advanced prompting techniques like chain-of-thought reasoning, and build patterns for handling different types of agent tasks.

## Learning Objectives
- Master OpenAI API integration with proper error handling and rate limiting
- Design effective system prompts and user interactions for consistent results
- Implement chain-of-thought and few-shot prompting for complex reasoning
- Build structured output patterns for reliable agent responses

## Files in this Session

### Hour 1: OpenAI API Integration
- `llm_agent.py` - Basic LLM agent implementation
- `openai_examples.py` - OpenAI API usage examples

### Hour 2: Advanced Prompting Techniques
- `advanced_prompts.py` - Advanced prompting strategies
- `prompt_templates.py` - Reusable prompt templates

## Review Questions
1. What makes a good system prompt?
2. How does chain-of-thought improve reasoning?
3. When should you use few-shot vs zero-shot prompting?

## Prerequisites
- OpenAI API key
- Understanding of JSON and API requests
- Basic knowledge of language models

## Installation
```bash
pip install openai
```

## Environment Setup
Create a `.env` file with your OpenAI API key:
```
OPENAI_API_KEY=your-api-key-here
```
