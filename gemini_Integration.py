# gemini_integration.py
import google.generativeai as genai
from dotenv import load_dotenv
import os
import logging
from PIL import Image
import json 

# Configure logging for this module
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class GeminiTextExtractor:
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
            logging.info("Gemini API initialized successfully with gemini-1.5-flash model.")
        except Exception as e:
            logging.error(f"Failed to initialize Gemini API: {str(e)}")
            raise
    
    def extract_uml_data(self, image: Image.Image, prompt: str = None) -> str:
        """
        Extracts structured UML data (class names, attributes, methods, and relations)
        from an image using the configured Gemini model, requesting a JSON output.

        Args:
            image (PIL.Image.Image): The image object from which to extract data.
            prompt (str, optional): The prompt to send to the Gemini model.
                                    If None, a default prompt for structured UML extraction is used.

        Returns:
            str: A JSON string containing the extracted UML data.

        Raises:
            ValueError: If the Gemini API returns an empty response or invalid JSON.
            Exception: For other errors during the API call.
        """
        try:
            if not prompt:
                # UPDATED DEFAULT PROMPT: Now includes instructions for relations
                prompt = (
                    "Analyze this handwritten UML class diagram. "
                    "Identify all class definitions and their relationships. "
                    "For each class, extract its name, its attributes, and its methods exactly as they appear. "
                    "For each relationship, identify the source class, the target class, "
                    "the type of relationship (e.g., 'Association', 'Generalization', 'Aggregation', 'Composition', 'Dependency'), "
                    "and any descriptive text or multiplicity if clearly visible. "
                    "Organize this information into a valid JSON object. "
                    "Ensure the JSON strictly adheres to the following structure. "
                    "Only include classes and relations that are clearly identifiable."
                    "\n\n"
                    "Example format:"
                    "```json\n"
                    "{\n"
                    "  \"classes\": [\n"
                    "    {\n"
                    "      \"name\": \"ClassName1\",\n"
                    "      \"attributes\": [\"-attribute1: Type\", \"+attribute2\"],\n"
                    "      \"methods\": [\"+method1()\", \"-method2(param: Type): ReturnType\"]\n"
                    "    },\n"
                    "    {\n"
                    "      \"name\": \"AnotherClass\",\n"
                    "      \"attributes\": [],\n"
                    "      \"methods\": [\"+someMethod()\"]\n"
                    "    }\n"
                    "  ],\n"
                    "  \"relations\": [\n"
                    "    {\n"
                    "      \"source_class\": \"ClassName1\",\n"
                    "      \"target_class\": \"AnotherClass\",\n"
                    "      \"type\": \"Association\",\n"
                    "      \"description\": \"1..* has a\"\n"
                    "    },\n"
                    "    {\n"
                    "      \"source_class\": \"ChildClass\",\n"
                    "      \"target_class\": \"ParentClass\",\n"
                    "      \"type\": \"Generalization\",\n"
                    "      \"description\": \"extends\"\n"
                    "    }\n"
                    "  ]\n"
                    "}\n"
                    "```\n\n"
                    "If no classes are detected, return: `{\"classes\": [], \"relations\": []}`. "
                    "If no relations are detected, return an empty 'relations' array. "
                    "Do not include any additional text or formatting outside the JSON block."
                )
            
            logging.info(f"Sending prompt to Gemini:\n{prompt[:200]}...")
            response = self.model.generate_content([prompt, image])
            
            if not response.text:
                raise ValueError("Gemini API returned an empty response.")
            
            cleaned_response_text = response.text.strip()
            if cleaned_response_text.startswith("```json") and cleaned_response_text.endswith("```"):
                cleaned_response_text = cleaned_response_text[len("```json"): -len("```")].strip()
            
            try:
                json.loads(cleaned_response_text)
            except json.JSONDecodeError as e:
                logging.error(f"Gemini returned invalid JSON: {cleaned_response_text[:500]}... Error: {e}")
                raise ValueError(f"Gemini returned invalid JSON. Error: {e}")

            return cleaned_response_text
        except Exception as e:
            logging.error(f"Gemini API error during structured UML data extraction: {str(e)}")
            raise

