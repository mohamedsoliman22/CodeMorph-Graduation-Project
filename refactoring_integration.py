# refactoring_integration.py
import google.generativeai as genai
from dotenv import load_dotenv
import os
import logging
import json

# Configure logging for this module
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class RefactoringGeminiExtractor:
    def __init__(self):
        self._setup_gemini()
    
    def _setup_gemini(self):
        """
        Initializes the Gemini API client.
        It loads the API key from 'api.env' using python-dotenv.
        """
        try:
            load_dotenv('api.env') 
            api_key = os.getenv("GEMINI_API_KEY")
            
            if not api_key:
                raise ValueError("GEMINI_API_KEY not found in environment variables. "
                                 "Please ensure it's set in your 'api.env' file or system environment.")
            
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash') # Using the recommended model
            logging.info("Gemini API initialized successfully for refactoring with gemini-1.5-flash model.")
        except Exception as e:
            logging.error(f"Failed to initialize Gemini API for refactoring: {str(e)}")
            raise

    def refactor_uml_data(self, uml_json_data: dict) -> dict: # Changed return type to dict
        """
        Sends existing UML JSON data to Gemini with a prompt to apply refactoring
        using a suitable design pattern, returning the refactored JSON and the pattern used.

        Args:
            uml_json_data (dict): The current UML data as a Python dictionary.

        Returns:
            dict: A dictionary containing the refactored UML data under 'refactored_uml_data'
                  and the design pattern explanation under 'design_pattern_used'.

        Raises:
            ValueError: If the Gemini API returns an empty response or invalid JSON.
            Exception: For other errors during the API call.
        """
        try:
            input_json_str = json.dumps(uml_json_data, indent=2) # Convert dict to pretty JSON string for prompt

            prompt = (
                "You are an expert in software design and refactoring. "
                "I will provide you with a JSON representation of a UML class diagram. "
                "Your task is to analyze this diagram and apply a suitable design pattern "
                "to refactor it, making it more robust, flexible, or maintainable. "
                "Choose the most appropriate design pattern (e.g., Strategy, Factory, Observer, Decorator, etc.) "
                "based on the given structure and common design problems. "
                "If no specific pattern immediately applies or if the diagram is too simple, "
                "propose a general refactoring improvement (e.g., better encapsulation, clearer responsibilities). "
                "The output MUST be a JSON object with two top-level keys: "
                "'refactored_uml_data' which contains the refactored UML classes and relations "
                "(adhering to the original classes/relations structure), "
                "and 'design_pattern_used' which is a string explaining the pattern applied and why. "
                "Do NOT include any additional text or formatting outside this specific JSON block. "
                "Only output the refactored JSON."
                "\n\n"
                "Example output format:"
                "```json\n"
                "{\n"
                "  \"refactored_uml_data\": {\n"
                "    \"classes\": [\n"
                "      {\n"
                "        \"name\": \"RefactoredClass\",\n"
                "        \"attributes\": [],\n"
                "        \"methods\": []\n"
                "      }\n"
                "    ],\n"
                "    \"relations\": []\n"
                "  },\n"
                "  \"design_pattern_used\": \"Strategy Pattern: Introduced an interface for algorithms.\"\n"
                "}\n"
                "```\n\n"
                "Here is the current UML JSON data to refactor:\n"
                f"```json\n{input_json_str}\n```\n\n"
                "Please provide the refactored UML JSON data and the pattern used:"
            )
            
            logging.info(f"Sending refactoring prompt to Gemini:\n{prompt[:500]}...") 
            response = self.model.generate_content(prompt)
            
            if not response.text:
                raise ValueError("Gemini API returned an empty response for refactoring.")
            
            cleaned_response_text = response.text.strip()
            if cleaned_response_text.startswith("```json") and cleaned_response_text.endswith("```"):
                cleaned_response_text = cleaned_response_text[len("```json"): -len("```")].strip()
            
            # Parse the full response JSON
            parsed_response = json.loads(cleaned_response_text) 

            # Validate the structure of the parsed response
            if "refactored_uml_data" not in parsed_response or "design_pattern_used" not in parsed_response:
                raise ValueError("Gemini refactoring response missing 'refactored_uml_data' or 'design_pattern_used' key.")
            
            return parsed_response # Return the full parsed dictionary
        except Exception as e:
            logging.error(f"Gemini API error during UML refactoring: {str(e)}")
            raise

