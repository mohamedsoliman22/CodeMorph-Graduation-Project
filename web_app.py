from flask import Flask, render_template, request, jsonify, send_from_directory, redirect, url_for, flash, session, send_file
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
import os
import base64
import json
import io
import logging
from PIL import Image
import cv2
import numpy as np
from ultralytics import YOLO
import requests
import zlib
from werkzeug.utils import secure_filename
import zipfile
import tempfile
from datetime import datetime
import gzip
from functools import wraps

# Import existing functionality from try_model.py
from gemini_Integration import GeminiTextExtractor
from refactoring_integration import RefactoringGeminiExtractor

# Import PlantUML encoding from try_model
from try_model import plantuml_encode

# Import authentication functionality
from auth import init_db, create_user, authenticate_user, get_user_by_id, User, update_last_login, log_user_activity, increment_user_stats, get_user_profile_data, change_user_password, create_project, get_user_projects, get_project_by_id, update_project_progress, delete_project, get_all_users, get_system_stats, toggle_user_status, delete_user_account, create_admin_user, get_user_projects_admin, get_project_by_id_admin, get_all_projects_admin, delete_project_admin

# Import SOLID principle checker
from solid_checker import analyze_solid_principles

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['SECRET_KEY'] = 'uml-diagram-processor-secret-key-2025'  # Change this in production

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

@login_manager.user_loader
def load_user(user_id):
    return get_user_by_id(int(user_id))

# Admin access decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('login'))
        if not current_user.is_admin:
            flash('Access denied. Administrator privileges required.', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Initialize database
init_db()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Performance optimization decorator for JSON responses
def compress_response(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        response = func(*args, **kwargs)
        
        # Only compress JSON responses
        if hasattr(response, 'is_json') and response.is_json and len(response.get_data()) > 1024:
            try:
                # Compress response data
                compressed_data = gzip.compress(response.get_data())
                response.data = compressed_data
                response.headers['Content-Encoding'] = 'gzip'
                response.headers['Content-Length'] = len(compressed_data)
            except Exception as e:
                # Fall back to uncompressed if compression fails
                logging.warning(f"Response compression failed: {e}")
                
        return response
    return wrapper

class UMLWebProcessor:
    """Web wrapper for the existing try_model.py functionality - Optimized"""
    
    def __init__(self):
        # Model paths
        self.text_model_path = r"C:\Users\Lenovo\Documents\Yolo_words\my_model\train\weights\best.pt"
        self.shapes_relations_model_path = r"C:\Users\Lenovo\Documents\yolo\my_model\train\weights\best.pt"
        
        # Lazy loading - models will be loaded on first use
        self._yolo_text_model = None
        self._yolo_shapes_relations_model = None
        self._model_loading = {'text': False, 'shapes': False}  # Track loading state
        
        # Initialize Gemini extractors (same as try_model.py)
        try:
            self.gemini_extractor = GeminiTextExtractor()
            self.refactoring_extractor = RefactoringGeminiExtractor()
            logging.info("Gemini API initialized successfully.")
        except Exception as e:
            logging.error(f"Failed to initialize Gemini: {str(e)}")
            self.gemini_extractor = None
            self.refactoring_extractor = None
            
        self.confidence_threshold = 0.5
        self.plantuml_server_url = "https://www.plantuml.com/plantuml/img/"
        
        # Performance settings
        self.max_image_size = (800, 600)  # Resize large images for faster processing
        self.detection_timeout = 30  # seconds
        
    @property
    def yolo_text_model(self):
        """Lazy load text detection model"""
        if self._yolo_text_model is None and not self._model_loading['text']:
            self._load_text_model()
        return self._yolo_text_model
    
    @property
    def yolo_shapes_relations_model(self):
        """Lazy load shapes detection model"""
        if self._yolo_shapes_relations_model is None and not self._model_loading['shapes']:
            self._load_shapes_model()
        return self._yolo_shapes_relations_model
    
    def _load_text_model(self):
        """Load text detection model"""
        try:
            self._model_loading['text'] = True
            logging.info("Loading text detection model...")
            if os.path.exists(self.text_model_path):
                self._yolo_text_model = YOLO(self.text_model_path, task='detect')
                # Test the model with a simple prediction to ensure it's working
                import numpy as np
                test_img = np.ones((640, 640, 3), dtype=np.uint8) * 255
                _ = self._yolo_text_model.predict(test_img, verbose=False)
                logging.info("Text detection model loaded and tested successfully")
            else:
                logging.error(f"Text model not found at {self.text_model_path}")
                self._yolo_text_model = None
        except Exception as e:
            logging.error(f"Failed to load text detection model: {str(e)}")
            self._yolo_text_model = None
        finally:
            self._model_loading['text'] = False
    
    def _load_shapes_model(self):
        """Load shapes detection model"""
        try:
            self._model_loading['shapes'] = True
            logging.info("Loading shapes detection model...")
            if os.path.exists(self.shapes_relations_model_path):
                self._yolo_shapes_relations_model = YOLO(self.shapes_relations_model_path, task='detect')
                # Test the model with a simple prediction to ensure it's working
                import numpy as np
                test_img = np.ones((640, 640, 3), dtype=np.uint8) * 255
                _ = self._yolo_shapes_relations_model.predict(test_img, verbose=False)
                logging.info("Shapes detection model loaded and tested successfully")
            else:
                logging.error(f"Shapes model not found at {self.shapes_relations_model_path}")
                self._yolo_shapes_relations_model = None
        except Exception as e:
            logging.error(f"Failed to load shapes detection model: {str(e)}")
            self._yolo_shapes_relations_model = None
        finally:
            self._model_loading['shapes'] = False
    
    def _resize_image_for_detection(self, image):
        """Resize image if too large for faster processing"""
        h, w = image.shape[:2]
        max_w, max_h = self.max_image_size
        
        if w > max_w or h > max_h:
            # Calculate scaling factor
            scale = min(max_w / w, max_h / h)
            new_w = int(w * scale)
            new_h = int(h * scale)
            
            resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
            logging.info(f"Image resized from {w}x{h} to {new_w}x{new_h} for faster processing")
            return resized, scale
        
        return image, 1.0
    
    def process_image_upload(self, image_file):
        """Process uploaded image and return base64 encoded versions"""
        try:
            # Save uploaded file
            filename = f"uploaded_{image_file.filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(filepath)
            
            # Load and process image
            image = cv2.imread(filepath)
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(image_rgb)
            
            # Convert to base64 for frontend display
            buffered = io.BytesIO()
            pil_image.save(buffered, format="JPEG")
            img_base64 = base64.b64encode(buffered.getvalue()).decode()
            
            return {
                'success': True,
                'image_path': filepath,
                'image_data': f"data:image/jpeg;base64,{img_base64}",
                'filename': filename
            }
        except Exception as e:
            logging.error(f"Error processing image upload: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def detect_objects(self, image_path, detection_type='text'):
        """Detect text or shapes using YOLO models - Optimized version"""
        import time
        start_time = time.time()
        
        try:
            logging.info(f"Starting optimized {detection_type} detection for image: {image_path}")
            
            # Validate inputs
            if not image_path or not os.path.exists(image_path):
                logging.error(f"Invalid image path: {image_path}")
                return {'success': False, 'error': f'Image file not found: {image_path}'}
            
            # Load and validate image first (before model loading)
            original_image = cv2.imread(image_path)
            if original_image is None:
                logging.error(f"Could not load image from path: {image_path}")
                return {'success': False, 'error': 'Could not load image file. Please check the file format.'}
            
            logging.info(f"Original image loaded, size: {original_image.shape}")
            
            # Resize image for faster processing
            detection_image, scale_factor = self._resize_image_for_detection(original_image)
            
            # Choose and load the appropriate model (lazy loading)
            logging.info(f"Loading {detection_type} model...")
            model_start = time.time()
            
            if detection_type == 'text':
                model = self.yolo_text_model
            else:
                model = self.yolo_shapes_relations_model
            
            if model is None:
                logging.error(f"Model not available for {detection_type} detection")
                return {'success': False, 'error': f'{detection_type} detection model failed to load'}
            
            model_load_time = time.time() - model_start
            logging.info(f"Model loaded in {model_load_time:.2f}s")
            
            # Run detection with timeout and optimizations
            detection_start = time.time()
            try:
                # Use resized image for detection (faster)
                results = model(detection_image, conf=self.confidence_threshold, verbose=False)
                detection_time = time.time() - detection_start
                logging.info(f"YOLO {detection_type} detection completed in {detection_time:.2f}s")
            except Exception as model_error:
                logging.error(f"YOLO model error during {detection_type} detection: {str(model_error)}")
                return {'success': False, 'error': f'Detection model failed: {str(model_error)}'}
            
            # Process results with scaling adjustment
            annotated_image = original_image.copy()
            detections = []
            
            if results is None or len(results) == 0:
                logging.warning(f"No detection results returned for {detection_type}")
            else:
                for result in results:
                    if result.boxes is not None and len(result.boxes) > 0:
                        for box in result.boxes:
                            try:
                                # Get bounding box coordinates with error checking
                                xyxy = box.xyxy[0].cpu().numpy()
                                if len(xyxy) != 4:
                                    logging.warning(f"Invalid bounding box format: {xyxy}")
                                    continue
                                    
                                # Scale coordinates back to original image size
                                x1, y1, x2, y2 = xyxy / scale_factor
                                confidence = float(box.conf[0].cpu().numpy())
                                class_id = int(box.cls[0].cpu().numpy())
                                
                                # Validate coordinates
                                if any(coord < 0 for coord in [x1, y1, x2, y2]):
                                    logging.warning(f"Invalid negative coordinates: {x1}, {y1}, {x2}, {y2}")
                                    continue
                                
                                # Draw bounding box on original size image
                                cv2.rectangle(annotated_image, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
                                
                                # Add label with error checking
                                if class_id < len(model.names):
                                    class_name = model.names[class_id]
                                    label = f"{class_name}: {confidence:.2f}"
                                    cv2.putText(annotated_image, label, (int(x1), max(int(y1)-10, 10)), 
                                              cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                                    
                                    detections.append({
                                        'bbox': [int(x1), int(y1), int(x2), int(y2)],
                                        'confidence': confidence,
                                        'class': class_name
                                    })
                                else:
                                    logging.warning(f"Invalid class_id {class_id} for model with {len(model.names)} classes")
                                    
                            except Exception as box_error:
                                logging.warning(f"Error processing detection box: {str(box_error)}")
                                continue
            
            logging.info(f"Found {len(detections)} {detection_type} objects")
            
            # Convert annotated image to base64 with optimized quality
            try:
                annotated_rgb = cv2.cvtColor(annotated_image, cv2.COLOR_BGR2RGB)
                pil_annotated = Image.fromarray(annotated_rgb)
                buffered = io.BytesIO()
                # Reduced quality for faster processing
                pil_annotated.save(buffered, format="JPEG", quality=75, optimize=True)
                annotated_base64 = base64.b64encode(buffered.getvalue()).decode()
            except Exception as img_error:
                logging.error(f"Error converting image to base64: {str(img_error)}")
                return {'success': False, 'error': f'Image processing failed: {str(img_error)}'}
            
            total_time = time.time() - start_time
            logging.info(f"Total {detection_type} detection completed in {total_time:.2f}s")
            
            return {
                'success': True,
                'detections': detections,
                'annotated_image': f"data:image/jpeg;base64,{annotated_base64}",
                'detection_type': detection_type,
                'processing_time': round(total_time, 2),
                'performance_info': {
                    'model_load_time': round(model_load_time, 2),
                    'detection_time': round(detection_time, 2),
                    'image_resized': scale_factor < 1.0,
                    'scale_factor': round(scale_factor, 2)
                }
            }
        except Exception as e:
            logging.error(f"Unexpected error in {detection_type} detection: {str(e)}")
            return {'success': False, 'error': f'Detection failed: {str(e)}'}
    
    def extract_uml_data(self, image_path):
        """Extract UML data using Gemini API"""
        try:
            if not self.gemini_extractor:
                return {'success': False, 'error': 'Gemini API not available'}
            
            # Load image
            image = cv2.imread(image_path)
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(image_rgb)
            
            # Extract UML data
            extracted_json_str = self.gemini_extractor.extract_uml_data(pil_image)
            uml_data = json.loads(extracted_json_str)
            
            return {
                'success': True,
                'uml_data': uml_data,
                'raw_response': extracted_json_str
            }
        except json.JSONDecodeError as e:
            logging.error(f"JSON parsing error: {str(e)}")
            return {'success': False, 'error': f'Failed to parse JSON response: {str(e)}'}
        except Exception as e:
            logging.error(f"Error extracting UML data: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def generate_plantuml(self, uml_data, text_only=False):
        """Generate PlantUML diagram from UML data"""
        try:
            # Generate PlantUML code (same logic as try_model.py)
            plantuml_code_lines = ["@startuml"]
            plantuml_code_lines.append("skinparam classAttributeIconSize 0")
            
            classes = uml_data.get("classes", [])
            for cls in classes:
                class_name = cls.get("name", "UnnamedClass").replace(" ", "_").replace("-", "_")
                plantuml_code_lines.append(f"class {class_name} {{")
                
                attributes = cls.get("attributes", [])
                for attr in attributes:
                    plantuml_code_lines.append(f"  {attr}")
                
                methods = cls.get("methods", [])
                for method in methods:
                    plantuml_code_lines.append(f"  {method}")
                
                plantuml_code_lines.append("}")
                plantuml_code_lines.append("")
            
            relations = uml_data.get("relations", [])
            for rel in relations:
                source = rel.get("source_class", "UnknownSource").replace(" ", "_").replace("-", "_")
                target = rel.get("target_class", "UnknownTarget").replace(" ", "_").replace("-", "_")
                rel_type = rel.get("type", "Association")
                description = rel.get("description", "")
                
                plantuml_arrow = "--"
                if rel_type.lower() == "generalization" or rel_type.lower() == "inheritance":
                    plantuml_arrow = "--|>"
                elif rel_type.lower() == "realization" or rel_type.lower() == "implements":
                    plantuml_arrow = "..|>"
                elif rel_type.lower() == "aggregation":
                    plantuml_arrow = "o--"
                elif rel_type.lower() == "composition":
                    plantuml_arrow = "*--"
                elif rel_type.lower() == "dependency":
                    plantuml_arrow = "..>"
                elif rel_type.lower() == "association":
                    plantuml_arrow = "--"
                
                relation_line = f"{source} {plantuml_arrow} {target}"
                if description:
                    relation_line += f" : {description}"
                plantuml_code_lines.append(relation_line)
                plantuml_code_lines.append("")
            
            plantuml_code_lines.append("@enduml")
            plantuml_code = "\n".join(plantuml_code_lines)
            
            result = {
                'success': True,
                'plantuml_code': plantuml_code
            }
            
            # If not text-only, generate diagram URL
            if not text_only:
                try:
                    encoded_plantuml = plantuml_encode(plantuml_code)
                    diagram_url = f"{self.plantuml_server_url}{encoded_plantuml}"
                    
                    # Try multiple PlantUML servers for redundancy
                    fallback_urls = [
                        f"https://www.plantuml.com/plantuml/img/{encoded_plantuml}",
                        f"https://plantuml.com/plantuml/img/{encoded_plantuml}",
                        f"http://www.plantuml.com/plantuml/img/{encoded_plantuml}",
                        f"https://kroki.io/plantuml/svg/{encoded_plantuml}"
                    ]
                    
                    result.update({
                        'diagram_url': diagram_url,
                        'fallback_urls': fallback_urls,
                        'encoded_plantuml': encoded_plantuml
                    })
                    
                    logging.info(f"Generated PlantUML diagram URL: {diagram_url}")
                except Exception as e:
                    logging.error(f"Could not generate diagram URL: {str(e)}")
                    import traceback
                    logging.error(f"Traceback: {traceback.format_exc()}")
            
            return result
        except Exception as e:
            logging.error(f"Error generating PlantUML: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def generate_code(self, uml_data, language='Python'):
        """Generate code from UML data"""
        try:
            if language.lower() == 'python':
                code = self._generate_python_code(uml_data)
            elif language.lower() == 'java':
                code = self._generate_java_code(uml_data)
            else:
                return {'success': False, 'error': f'Unsupported language: {language}'}
            
            return {
                'success': True,
                'code': code,
                'language': language
            }
        except Exception as e:
            logging.error(f"Error generating {language} code: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def _generate_python_code(self, uml_data):
        """Generate Python code (same logic as try_model.py)"""
        python_code_lines = ["# Generated Python Code from UML Diagram"]
        python_code_lines.append("import abc # For Abstract Base Classes (interfaces)")
        python_code_lines.append("")

        class_names = {cls.get("name", "UnnamedClass").replace(" ", "_").replace("-", "_") for cls in uml_data.get("classes", [])}
        
        classes = uml_data.get("classes", [])
        for cls in classes:
            class_name = cls.get("name", "UnnamedClass").replace(" ", "_").replace("-", "_")
            
            # Find inheritance relationships
            parents = []
            for rel in uml_data.get("relations", []):
                if rel.get("source_class", "").replace(" ", "_").replace("-", "_") == class_name:
                    if rel.get("type", "").lower() == "generalization" or rel.get("type", "").lower() == "inheritance":
                        target_class = rel.get("target_class", "").replace(" ", "_").replace("-", "_")
                        if target_class in class_names: 
                            parents.append(target_class)
                    elif rel.get("type", "").lower() == "realization" or rel.get("type", "").lower() == "implements":
                        target_class = rel.get("target_class", "").replace(" ", "_").replace("-", "_")
                        if target_class in class_names:
                            parents.append(f"abc.ABC") 
            
            parent_str = ""
            if parents:
                parent_str = f"({', '.join(parents)})"
            
            python_code_lines.append(f"class {class_name}{parent_str}:")
            
            attributes = cls.get("attributes", [])
            methods = cls.get("methods", [])

            if not attributes and not methods:
                python_code_lines.append("    pass")
            else:
                if attributes:
                    init_params = ["self"]
                    init_body = []
                    for attr in attributes:
                        cleaned_attr = attr.strip()
                        if cleaned_attr and (cleaned_attr[0] in ['+', '-', '#']):
                            cleaned_attr = cleaned_attr[1:].strip()
                        
                        attr_name_parts = cleaned_attr.split(':')
                        attr_name = attr_name_parts[0].strip().split(' ')[0] 
                        
                        attr_name = ''.join(c for c in attr_name if c.isalnum() or c == '_').lstrip('0123456789')
                        if not attr_name: attr_name = "unnamed_attribute" 

                        init_params.append(attr_name)
                        init_body.append(f"        self.{attr_name} = {attr_name}")
                    
                    if init_params:
                        python_code_lines.append(f"    def __init__({', '.join(init_params)}):")
                        if init_body:
                            python_code_lines.extend(init_body)
                        else:
                            python_code_lines.append("        pass") 
                    else:
                         python_code_lines.append("    def __init__(self):")
                         python_code_lines.append("        pass")
                
                for method in methods:
                    import re
                    cleaned_method = method.strip()
                    if cleaned_method and (cleaned_method[0] in ['+', '-', '#']):
                        cleaned_method = cleaned_method[1:].strip()

                    method_signature_match = re.match(r"([a-zA-Z_][a-zA-Z0-9_]*)\((.*)\)(:.*)?", cleaned_method)
                    if method_signature_match:
                        method_name = method_signature_match.group(1)
                        params_str = method_signature_match.group(2)
                        return_type = method_signature_match.group(3) or ""
                        
                        params = [p.strip() for p in params_str.split(',') if p.strip()]
                        
                        full_params = ["self"]
                        if params:
                            cleaned_params = [p.split(':')[0].strip() for p in params]
                            full_params.extend(cleaned_params)
                        
                        python_code_lines.append(f"    def {method_name}({', '.join(full_params)}){return_type}:")
                        python_code_lines.append("        pass") 
                    else:
                        python_code_lines.append(f"    # Could not parse method: {method}")
                        python_code_lines.append(f"    def {cleaned_method.split('(')[0].strip()}(self):")
                        python_code_lines.append("        pass")
            
            python_code_lines.append("") 

        # Add relationship comments
        python_code_lines.append("# --- Relations ---")
        relations = uml_data.get("relations", [])
        for rel in relations:
            source = rel.get("source_class", "UnknownSource").replace(" ", "_").replace("-", "_")
            target = rel.get("target_class", "UnknownTarget").replace(" ", "_").replace("-", "_")
            rel_type = rel.get("type", "Association")
            description = rel.get("description", "")

            if rel_type.lower() == "association" or rel_type.lower() == "aggregation" or rel_type.lower() == "composition":
                python_code_lines.append(f"# {source} {rel_type} {target}")
                python_code_lines.append(f"# Consider adding an attribute in {source} like: {target.lower()}: '{target}'")
            elif rel_type.lower() == "dependency":
                python_code_lines.append(f"# {source} depends on {target}")
                python_code_lines.append(f"# This might imply {target} is used as a parameter or local variable in {source}'s methods.")
            
            python_code_lines.append("")
        
        return "\n".join(python_code_lines)
    
    def _generate_java_code(self, uml_data):
        """Generate Java code (same logic as try_model.py)"""
        java_code_lines = ["// Generated Java Code from UML Diagram"]
        java_code_lines.append("import java.util.List;")
        java_code_lines.append("import java.util.ArrayList;")
        java_code_lines.append("")

        # Map class names to their actual names to handle inheritance correctly
        class_name_map = {cls.get("name", "UnnamedClass").replace(" ", "_").replace("-", "_"): cls.get("name", "UnnamedClass") for cls in uml_data.get("classes", [])}

        # First pass: Identify interfaces
        interfaces = set()
        for rel in uml_data.get("relations", []):
            if rel.get("type", "").lower() == "realization" or rel.get("type", "").lower() == "implements":
                target_class = rel.get("target_class", "").replace(" ", "_").replace("-", "_")
                if target_class in class_name_map:
                    interfaces.add(class_name_map[target_class])

        # Process classes
        classes = uml_data.get("classes", [])
        for cls in classes:
            class_name_raw = cls.get("name", "UnnamedClass")
            class_name_sanitized = class_name_raw.replace(" ", "_").replace("-", "_")

            # Determine inheritance (extends) and interfaces (implements)
            extends_clause = ""
            implements_clause = ""
            current_implements = []

            for rel in uml_data.get("relations", []):
                if rel.get("source_class", "").replace(" ", "_").replace("-", "_") == class_name_sanitized:
                    target_class_sanitized = rel.get("target_class", "").replace(" ", "_").replace("-", "_")
                    target_class_raw = class_name_map.get(target_class_sanitized, target_class_sanitized)

                    if rel.get("type", "").lower() == "generalization" or rel.get("type", "").lower() == "inheritance":
                        extends_clause = f" extends {target_class_raw}"
                    elif rel.get("type", "").lower() == "realization" or rel.get("type", "").lower() == "implements":
                        current_implements.append(target_class_raw)
            
            if current_implements:
                implements_clause = f" implements {', '.join(current_implements)}"

            # Declare as interface if it's implemented by other classes
            if class_name_raw in interfaces:
                java_code_lines.append(f"public interface {class_name_raw} {{")
                # Interface methods are implicitly public and abstract
                for method in cls.get("methods", []):
                    import re
                    cleaned_method = method.strip()
                    if cleaned_method and (cleaned_method[0] in ['+', '-', '#']):
                        cleaned_method = cleaned_method[1:].strip()
                    
                    method_signature_match = re.match(r"([a-zA-Z_][a-zA-Z0-9_]*)\((.*)\)(:.*)?", cleaned_method)
                    if method_signature_match:
                        method_name = method_signature_match.group(1)
                        params_str = method_signature_match.group(2)
                        return_type = method_signature_match.group(3) or ": void" # Default to void
                        return_type = return_type.replace(":", "").strip() # Remove ':' and trim
                        
                        params = [p.strip() for p in params_str.split(',') if p.strip()]
                        
                        java_code_lines.append(f"    {return_type} {method_name}({', '.join(params)});")
                    else:
                        java_code_lines.append(f"    // Could not parse method for interface: {method}")
                java_code_lines.append("}")
                java_code_lines.append("")
                continue # Skip class generation for interfaces

            java_code_lines.append(f"public class {class_name_raw}{extends_clause}{implements_clause} {{")
            
            attributes = cls.get("attributes", [])
            methods = cls.get("methods", [])

            # Attributes
            for attr in attributes:
                import re
                # Example: -attributeName: Type -> private Type attributeName;
                visibility = "private" # Default
                cleaned_attr = attr.strip()
                if cleaned_attr.startswith('+'): visibility = "public"
                elif cleaned_attr.startswith('-'): visibility = "private"
                elif cleaned_attr.startswith('#'): visibility = "protected"
                
                cleaned_attr = cleaned_attr[1:].strip() if cleaned_attr and cleaned_attr[0] in ['+', '-', '#'] else cleaned_attr

                attr_parts = [p.strip() for p in cleaned_attr.split(':')]
                attr_name = attr_parts[0]
                attr_type = attr_parts[1] if len(attr_parts) > 1 else "Object" # Default type

                java_code_lines.append(f"    {visibility} {attr_type} {attr_name};")
            java_code_lines.append("")

            # Constructor (simple, takes all attributes)
            if attributes:
                constructor_params = []
                constructor_body = []
                for attr in attributes:
                    cleaned_attr = attr.strip()
                    if cleaned_attr and (cleaned_attr[0] in ['+', '-', '#']):
                        cleaned_attr = cleaned_attr[1:].strip()
                    
                    attr_parts = [p.strip() for p in cleaned_attr.split(':')]
                    attr_name = attr_parts[0]
                    attr_type = attr_parts[1] if len(attr_parts) > 1 else "Object"
                    
                    constructor_params.append(f"{attr_type} {attr_name}")
                    constructor_body.append(f"        this.{attr_name} = {attr_name};")
                
                java_code_lines.append(f"    public {class_name_raw}({', '.join(constructor_params)}) {{")
                java_code_lines.extend(constructor_body)
                java_code_lines.append("    }")
                java_code_lines.append("")

            # Methods
            for method in methods:
                import re
                # Example: +methodName(param: Type): ReturnType -> public ReturnType methodName(Type param) { ... }
                visibility = "public" # Default
                cleaned_method = method.strip()
                if cleaned_method.startswith('+'): visibility = "public"
                elif cleaned_method.startswith('-'): visibility = "private"
                elif cleaned_method.startswith('#'): visibility = "protected"

                cleaned_method = cleaned_method[1:].strip() if cleaned_method and cleaned_method[0] in ['+', '-', '#'] else cleaned_method

                method_signature_match = re.match(r"([a-zA-Z_][a-zA-Z0-9_]*)\((.*)\)(:.*)?", cleaned_method)
                if method_signature_match:
                    method_name = method_signature_match.group(1)
                    params_str = method_signature_match.group(2)
                    return_type = method_signature_match.group(3) or ": void" # Default to void
                    return_type = return_type.replace(":", "").strip()

                    params = [p.strip() for p in params_str.split(',') if p.strip()]
                    
                    java_code_lines.append(f"    {visibility} {return_type} {method_name}({', '.join(params)}) {{")
                    java_code_lines.append("        // TODO: Implement method logic")
                    java_code_lines.append("    }")
                else:
                    java_code_lines.append(f"    // Could not parse method: {method}")
                    # Fallback for unparseable methods
                    java_code_lines.append(f"    public void {cleaned_method.split('(')[0].strip()}() {{")
                    java_code_lines.append("        // TODO: Implement method logic")
                    java_code_lines.append("    }")
                java_code_lines.append("")

            java_code_lines.append("}")
            java_code_lines.append("") 

        # Relations as comments or simplified attributes
        java_code_lines.append("// --- Relations ---")
        relations = uml_data.get("relations", [])
        for rel in relations:
            source = rel.get("source_class", "UnknownSource")
            target = rel.get("target_class", "UnknownTarget")
            rel_type = rel.get("type", "Association")
            description = rel.get("description", "")

            if rel_type.lower() == "association" or rel_type.lower() == "aggregation" or rel_type.lower() == "composition":
                java_code_lines.append(f"// {source} {rel_type} {target}")
                java_code_lines.append(f"// Consider adding an attribute in {source} like: private {target} {target.lower()};")
            elif rel_type.lower() == "dependency":
                java_code_lines.append(f"// {source} depends on {target}")
                java_code_lines.append(f"// This might imply {target} is used as a parameter or local variable in {source}'s methods.")
            
            java_code_lines.append("")
        
        return "\n".join(java_code_lines)
    
    def refactor_uml(self, uml_data):
        """Apply refactoring using Gemini API"""
        try:
            if not self.refactoring_extractor:
                return {'success': False, 'error': 'Refactoring API not available'}
            
            # refactor_uml_data returns a dict, not a JSON string
            refactored_response = self.refactoring_extractor.refactor_uml_data(uml_data)
            
            # Extract the refactored UML data from the response
            refactored_data = refactored_response.get('refactored_uml_data', {})
            design_pattern = refactored_response.get('design_pattern_used', 'Pattern not specified')
            
            return {
                'success': True,
                'refactored_data': refactored_data,
                'design_pattern_used': design_pattern,
                'raw_response': refactored_response
            }
        except Exception as e:
            logging.error(f"Error in refactoring: {str(e)}")
            return {'success': False, 'error': str(e)}

# Initialize processor
processor = UMLWebProcessor()

# Authentication Routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not username or not password:
            flash('Please fill in all fields', 'error')
            return render_template('login.html')
        
        # Get user's IP address for security tracking
        user_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.environ.get('REMOTE_ADDR', 'unknown'))
        
        success, result = authenticate_user(username, password, user_ip)
        if success:
            login_user(result)
            update_last_login(result.id)
            log_user_activity(result.id, 'login', f'User logged in from IP: {user_ip}')
            flash(f'Welcome back, {result.username}!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash(result, 'error')
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # Validation
        if not all([username, email, password, confirm_password]):
            flash('Please fill in all fields', 'error')
            return render_template('signup.html')
        
        if len(username) < 3:
            flash('Username must be at least 3 characters long', 'error')
            return render_template('signup.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long', 'error')
            return render_template('signup.html')
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return render_template('signup.html')
        
        # Create user
        success, result = create_user(username, email, password)
        if success:
            login_user(result)
            flash(f'Account created successfully! Welcome, {result.username}!', 'success')
            return redirect(url_for('index'))
        else:
            flash(result, 'error')
    
    return render_template('signup.html')

@app.route('/logout')
@login_required
def logout():
    log_user_activity(current_user.id, 'logout', 'User logged out')
    logout_user()
    flash('You have been logged out successfully', 'info')
    return redirect(url_for('login'))

@app.route('/profile')
@login_required
def profile():
    try:
        logging.info(f"Profile page requested for user ID: {current_user.id}")
        profile_data = get_user_profile_data(current_user.id)
        
        if not profile_data:
            logging.error(f"Could not load profile data for user ID: {current_user.id}")
            # Create default profile data if none exists
            profile_data = {
                'username': current_user.username,
                'email': current_user.email,
                'created_at': 'Unknown',
                'last_login': None,
                'diagrams_processed': 0,
                'total_detections': 0,
                'recent_activity': [],
                'monthly_activity': 0
            }
            logging.info("Using default profile data")
        
        logging.info(f"Profile data loaded successfully for user: {profile_data.get('username')}")
        return render_template('profile.html', profile_data=profile_data)
        
    except Exception as e:
        logging.error(f"Error loading profile page: {str(e)}")
        flash(f'Error loading profile: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/change-password', methods=['POST'])
@login_required
def change_password():
    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_new_password = request.form.get('confirm_new_password')
    
    if not all([current_password, new_password, confirm_new_password]):
        flash('Please fill in all password fields', 'error')
        return redirect(url_for('profile'))
    
    if new_password != confirm_new_password:
        flash('New passwords do not match', 'error')
        return redirect(url_for('profile'))
    
    if len(new_password) < 6:
        flash('New password must be at least 6 characters long', 'error')
        return redirect(url_for('profile'))
    
    success, message = change_user_password(current_user.id, current_password, new_password)
    if success:
        log_user_activity(current_user.id, 'password_change', 'Password changed successfully')
        flash(message, 'success')
    else:
        flash(message, 'error')
    
    return redirect(url_for('profile'))

# Main Routes
@app.route('/')
@login_required
def index():
    return render_template('index.html')

@app.route('/api/upload', methods=['POST'])
@login_required
def upload_image():
    if 'image' not in request.files:
        return jsonify({'success': False, 'error': 'No image file provided'})
    
    file = request.files['image']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'})
    
    try:
        # Process the image upload
        result = processor.process_image_upload(file)
        
        if result['success']:
            # Create a project for this upload
            original_filename = secure_filename(file.filename)
            project_name = f"UML Project - {original_filename}"
            
            success, project_id = create_project(
                user_id=current_user.id,
                project_name=project_name,
                image_filename=result['filename'],
                image_path=result['image_path']
            )
            
            if success:
                result['project_id'] = project_id
                result['project_name'] = project_name
                log_user_activity(current_user.id, 'project_created', f'Created project: {project_name}')
                logging.info(f"Project created successfully: {project_id}")
            else:
                logging.error(f"Failed to create project: {project_id}")
                # Continue anyway, just log the error
                result['project_id'] = None
                
            log_user_activity(current_user.id, 'upload', f'Uploaded image: {result["filename"]}')
            
        return jsonify(result)
    except Exception as e:
        logging.error(f"Error in upload endpoint: {str(e)}")
        return jsonify({'success': False, 'error': f'Upload failed: {str(e)}'})

@app.route('/api/detect', methods=['POST'])
@login_required
def detect_objects():
    """Optimized detection endpoint with better performance monitoring"""
    import time
    start_time = time.time()
    
    try:
        logging.info("=== Optimized Detection API endpoint called ===")
        
        # Validate request
        if not request.json:
            logging.error("No JSON data provided in request")
            return jsonify({'success': False, 'error': 'No JSON data provided'})
            
        data = request.json
        logging.info(f"Request data received: {data}")
        
        image_path = data.get('image_path')
        detection_type = data.get('type', 'text')
        project_id = data.get('project_id')  # Optional project ID
        
        logging.info(f"Image path: {image_path}")
        logging.info(f"Detection type: {detection_type}")
        logging.info(f"Project ID: {project_id}")
        
        # Validate parameters
        if not image_path:
            logging.error("No image path provided")
            return jsonify({'success': False, 'error': 'No image path provided'})
            
        if detection_type not in ['text', 'shapes']:
            logging.error(f"Invalid detection type: {detection_type}")
            return jsonify({'success': False, 'error': f'Invalid detection type: {detection_type}. Must be "text" or "shapes"'})
        
        # Check file exists and is readable
        if not os.path.exists(image_path):
            logging.error(f"Image file not found: {image_path}")
            return jsonify({'success': False, 'error': f'Image file not found: {image_path}'})
            
        if not os.access(image_path, os.R_OK):
            logging.error(f"Image file not readable: {image_path}")
            return jsonify({'success': False, 'error': f'Image file not readable: {image_path}'})
        
        logging.info(f"Starting optimized {detection_type} detection for {image_path}")
        
        # Check model availability and prevent concurrent loading
        if detection_type == 'text':
            if processor._model_loading['text']:
                return jsonify({
                    'success': False, 
                    'error': 'Text detection model is currently loading. Please wait a moment and try again.',
                    'model_status': 'loading'
                })
            model_status = "Ready"
        else:
            if processor._model_loading['shapes']:
                return jsonify({
                    'success': False, 
                    'error': 'Shapes detection model is currently loading. Please wait a moment and try again.',
                    'model_status': 'loading'
                })
            model_status = "Ready"
        
        logging.info(f"Model status: {model_status}")
        
        # Run detection with performance monitoring
        detection_start = time.time()
        result = processor.detect_objects(image_path, detection_type)
        detection_end = time.time()
        
        # Add timing information
        endpoint_time = detection_end - start_time
        logging.info(f"API detection endpoint completed in {endpoint_time:.2f}s")
        
        # Log result summary and user activity
        if result.get('success'):
            detections_count = len(result.get('detections', []))
            processing_time = result.get('processing_time', endpoint_time)
            
            logging.info(f"Detection successful: {detections_count} objects found in {processing_time:.2f}s")
            
            # Enhanced activity logging with performance info
            activity_msg = f'{detection_type} detection: {detections_count} objects found ({processing_time:.1f}s)'
            log_user_activity(current_user.id, 'detection', activity_msg)
            increment_user_stats(current_user.id, 0, detections_count)
            
            # Update project progress if project_id is provided
            if project_id:
                update_data = {}
                if detection_type == 'text':
                    update_data['text_detection_completed'] = True
                elif detection_type == 'shapes':
                    update_data['shapes_detection_completed'] = True
                
                if update_data:
                    update_data['status'] = 'processing'
                    update_project_progress(project_id, **update_data)
                    logging.info(f"Updated project {project_id} progress: {update_data}")
            
            # Add endpoint timing to result
            result['api_processing_time'] = round(endpoint_time, 2)
                    
        else:
            error_msg = result.get('error', 'Unknown error')
            logging.error(f"Detection failed after {endpoint_time:.2f}s: {error_msg}")
            
            # Add timing info even to failed requests
            result['api_processing_time'] = round(endpoint_time, 2)
            
        return jsonify(result)
        
    except Exception as e:
        endpoint_time = time.time() - start_time
        logging.error(f"Error in detect API endpoint after {endpoint_time:.2f}s: {str(e)}")
        logging.error(f"Exception type: {type(e).__name__}")
        import traceback
        logging.error(f"Traceback: {traceback.format_exc()}")
        return jsonify({
            'success': False, 
            'error': f'Server error: {str(e)}',
            'api_processing_time': round(endpoint_time, 2)
        })

@app.route('/api/extract-uml', methods=['POST'])
@login_required
def extract_uml():
    data = request.json
    image_path = data.get('image_path')
    project_id = data.get('project_id')  # Optional project ID
    
    if not image_path or not os.path.exists(image_path):
        return jsonify({'success': False, 'error': 'Invalid image path'})
    
    result = processor.extract_uml_data(image_path)
    if result['success']:
        log_user_activity(current_user.id, 'extraction', 'UML data extracted successfully')
        increment_user_stats(current_user.id, 1, 0)  # Increment diagrams processed
        
        # Update project progress if project_id is provided
        if project_id:
            update_project_progress(
                project_id, 
                uml_extraction_completed=True,
                uml_data=json.dumps(result['uml_data']),
                status='extracted'
            )
            logging.info(f"Updated project {project_id} with UML extraction completion")
            
    return jsonify(result)

@app.route('/api/generate-plantuml', methods=['POST'])
@login_required
def generate_plantuml():
    data = request.json
    uml_data = data.get('uml_data')
    text_only = data.get('text_only', False)
    project_id = data.get('project_id')  # Optional project ID
    
    if not uml_data:
        return jsonify({'success': False, 'error': 'No UML data provided'})
    
    result = processor.generate_plantuml(uml_data, text_only)
    if result['success']:
        log_user_activity(current_user.id, 'plantuml_generation', f'PlantUML diagram generated (text_only: {text_only})')
        
        # Update project progress if project_id is provided
        if project_id:
            update_project_progress(
                project_id,
                plantuml_generated=True,
                plantuml_code=result.get('plantuml_code', ''),
                status='plantuml_generated'
            )
            logging.info(f"Updated project {project_id} with PlantUML generation completion")
            
    return jsonify(result)

@app.route('/api/generate-code', methods=['POST'])
@login_required
def generate_code():
    data = request.json
    uml_data = data.get('uml_data')
    language = data.get('language', 'Python')
    project_id = data.get('project_id')  # Optional project ID
    
    if not uml_data:
        return jsonify({'success': False, 'error': 'No UML data provided'})
    
    result = processor.generate_code(uml_data, language)
    if result['success']:
        log_user_activity(current_user.id, 'code_generation', f'Code generated in {language}')
        
        # Update project progress if project_id is provided
        if project_id:
            update_project_progress(
                project_id,
                code_generated=True,
                generated_code=result.get('code', ''),
                code_language=language,
                status='completed'
            )
            logging.info(f"Updated project {project_id} with code generation completion")
            
    return jsonify(result)

@app.route('/api/refactor-uml', methods=['POST'])
@login_required
def refactor_uml():
    data = request.json
    uml_data = data.get('uml_data')
    
    if not uml_data:
        return jsonify({'success': False, 'error': 'No UML data provided'})
    
    result = processor.refactor_uml(uml_data)
    if result['success']:
        log_user_activity(current_user.id, 'refactoring', 'UML diagram refactored with design pattern')
    return jsonify(result)

@app.route('/api/analyze-solid', methods=['POST'])
@login_required
@compress_response
def analyze_solid():
    """Analyze UML data against SOLID principles - Optimized"""
    try:
        data = request.json
        uml_data = data.get('uml_data')
        project_id = data.get('project_id')
        
        if not uml_data:
            return jsonify({'success': False, 'error': 'No UML data provided for SOLID analysis'})
        
        # Check for empty or invalid UML data
        if not uml_data.get('classes'):
            return jsonify({
                'success': False, 
                'error': 'No classes found in UML data. Please ensure the UML extraction step completed successfully and contains valid class definitions.'
            })
        
        # Perform SOLID analysis with optimized functions
        analysis_result = analyze_solid_principles(uml_data)
        
        # Async database operations (non-blocking)
        def update_db_async():
            try:
                if project_id:
                    update_project_progress(project_id, solid_analysis_completed=True, 
                                          solid_analysis_data=json.dumps(analysis_result, separators=(',', ':')))
                log_user_activity(current_user.id, 'solid_analysis', 'Performed SOLID principles analysis')
                increment_user_stats(current_user.id, 'detections', 1)
            except Exception as e:
                logging.warning(f"Background database update failed: {e}")
        
        # Start background task (in production, use Celery or similar)
        import threading
        thread = threading.Thread(target=update_db_async)
        thread.daemon = True
        thread.start()
        
        # Return response immediately
        return jsonify({
            'success': True,
            'analysis': analysis_result
        })
        
    except Exception as e:
        logging.error(f"Error in SOLID analysis: {str(e)}")
        return jsonify({'success': False, 'error': f'SOLID analysis failed: {str(e)}'})

@app.route('/uploads/<filename>')
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Project Management Routes
@app.route('/api/projects', methods=['GET'])
@login_required
def get_projects():
    """Get all projects for the current user"""
    try:
        projects = get_user_projects(current_user.id)
        return jsonify({'success': True, 'projects': projects})
    except Exception as e:
        logging.error(f"Error getting projects: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/projects/<int:project_id>', methods=['GET'])
@login_required
def get_project(project_id):
    """Get a specific project"""
    try:
        project = get_project_by_id(project_id, current_user.id)
        if project:
            return jsonify({'success': True, 'project': project})
        else:
            return jsonify({'success': False, 'error': 'Project not found'})
    except Exception as e:
        logging.error(f"Error getting project {project_id}: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/projects/<int:project_id>/resume', methods=['POST'])
@login_required
def resume_project(project_id):
    """Resume working on a project"""
    try:
        project = get_project_by_id(project_id, current_user.id)
        if not project:
            return jsonify({'success': False, 'error': 'Project not found'})
        
        # Return project data for resuming
        result = {
            'success': True,
            'project': project,
            'image_path': project['image_path'],
            'project_id': project_id
        }
        
        # If we have UML data, include it
        if project.get('uml_data'):
            try:
                result['uml_data'] = json.loads(project['uml_data'])
            except json.JSONDecodeError:
                pass
                
        log_user_activity(current_user.id, 'project_resumed', f'Resumed project: {project["project_name"]}')
        return jsonify(result)
        
    except Exception as e:
        logging.error(f"Error resuming project {project_id}: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/projects/<int:project_id>', methods=['DELETE'])
@login_required
def delete_project_route(project_id):
    """Delete a project"""
    try:
        success, message = delete_project(project_id, current_user.id)
        if success:
            log_user_activity(current_user.id, 'project_deleted', f'Deleted project ID: {project_id}')
        return jsonify({'success': success, 'message': message})
    except Exception as e:
        logging.error(f"Error deleting project {project_id}: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/projects/<int:project_id>/export', methods=['GET'])
@login_required
def export_project(project_id):
    """Export all project data as a zip file"""
    try:
        # Get project data
        project = get_project_by_id(project_id, current_user.id)
        if not project:
            return jsonify({'success': False, 'error': 'Project not found'})
        
        # Create a temporary file for the zip
        import tempfile
        import shutil
        
        # Create temp directory that we'll manage manually
        temp_dir = tempfile.mkdtemp()
        
        try:
            project_folder = os.path.join(temp_dir, f"project_{project_id}_{project['project_name'].replace(' ', '_').replace('/', '_')}")
            os.makedirs(project_folder, exist_ok=True)
            
            # 1. Copy the original image
            if os.path.exists(project['image_path']):
                original_image_name = f"original_{project['image_filename']}"
                original_image_path = os.path.join(project_folder, original_image_name)
                shutil.copy2(project['image_path'], original_image_path)
                logging.info(f"Copied original image to: {original_image_path}")
            
            # 2. Save UML JSON data if available
            if project.get('uml_data'):
                uml_file_path = os.path.join(project_folder, 'uml_data.json')
                try:
                    uml_data = json.loads(project['uml_data']) if isinstance(project['uml_data'], str) else project['uml_data']
                    with open(uml_file_path, 'w', encoding='utf-8') as f:
                        json.dump(uml_data, f, indent=2, ensure_ascii=False)
                    logging.info(f"Saved UML data to: {uml_file_path}")
                except Exception as e:
                    logging.warning(f"Error saving UML data: {e}")
            
            # 3. Save PlantUML code if available
            if project.get('plantuml_code'):
                plantuml_file_path = os.path.join(project_folder, 'diagram.puml')
                with open(plantuml_file_path, 'w', encoding='utf-8') as f:
                    f.write(project['plantuml_code'])
                logging.info(f"Saved PlantUML code to: {plantuml_file_path}")
            
            # 4. Save generated code if available
            if project.get('generated_code') and project.get('code_language'):
                language = project['code_language'].lower()
                extension = 'py' if language == 'python' else 'java' if language == 'java' else 'txt'
                code_file_path = os.path.join(project_folder, f'generated_code.{extension}')
                with open(code_file_path, 'w', encoding='utf-8') as f:
                    f.write(project['generated_code'])
                logging.info(f"Saved generated code to: {code_file_path}")
            
            # 5. Create a project summary report
            report_path = os.path.join(project_folder, 'project_report.md')
            create_project_report(project, report_path)
            
            # 6. Create project metadata file
            metadata_path = os.path.join(project_folder, 'project_metadata.json')
            create_project_metadata(project, metadata_path)
            
            # 7. Create the zip file with a proper temporary file
            zip_filename = f"CodeMorph_Project_{project_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            
            # Create a named temporary file for the zip
            zip_fd, zip_path = tempfile.mkstemp(suffix='.zip', prefix='codemorph_export_')
            
            try:
                with os.fdopen(zip_fd, 'wb') as zip_file:
                    with zipfile.ZipFile(zip_file, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zipf:
                        for root, dirs, files in os.walk(project_folder):
                            for file in files:
                                file_path = os.path.join(root, file)
                                # Create relative path for the zip archive
                                arcname = os.path.relpath(file_path, temp_dir)
                                zipf.write(file_path, arcname)
                
                logging.info(f"Created export zip: {zip_path}")
                
                # Verify the zip file was created and has content
                if not os.path.exists(zip_path) or os.path.getsize(zip_path) == 0:
                    raise Exception("Zip file was not created properly")
                
                # Log the export activity
                log_user_activity(current_user.id, 'project_exported', f'Exported project: {project["project_name"]}')
                
                # Send the zip file
                def cleanup():
                    """Clean up temporary files after sending"""
                    try:
                        if os.path.exists(zip_path):
                            os.unlink(zip_path)
                        if os.path.exists(temp_dir):
                            shutil.rmtree(temp_dir)
                    except Exception as e:
                        logging.warning(f"Cleanup error: {e}")
                
                # Send file and schedule cleanup
                response = send_file(
                    zip_path,
                    as_attachment=True,
                    download_name=zip_filename,
                    mimetype='application/zip'
                )
                
                # Add cleanup after response
                @response.call_on_close
                def cleanup_files():
                    cleanup()
                
                return response
                
            except Exception as zip_error:
                # Clean up the zip file descriptor if there was an error
                try:
                    os.close(zip_fd)
                except:
                    pass
                if os.path.exists(zip_path):
                    os.unlink(zip_path)
                raise zip_error
                
        finally:
            # Clean up the project folder
            if os.path.exists(temp_dir):
                try:
                    shutil.rmtree(temp_dir)
                except Exception as cleanup_error:
                    logging.warning(f"Error cleaning up temp directory: {cleanup_error}")
            
    except Exception as e:
        logging.error(f"Error exporting project {project_id}: {str(e)}")
        import traceback
        logging.error(f"Traceback: {traceback.format_exc()}")
        return jsonify({'success': False, 'error': f'Export failed: {str(e)}'})

def create_project_report(project, report_path):
    """Create a detailed project report in Markdown format"""
    try:
        report_content = f"""# CodeMorph Project Report

## Project Information
- **Project Name:** {project['project_name']}
- **Project ID:** {project['id']}
- **Created:** {project['created_at']}
- **Last Modified:** {project['last_modified']}
- **Status:** {project['status'].replace('_', ' ').title()}

## Progress Summary
- **Text Detection:** {'✅ Completed' if project['text_detection_completed'] else '❌ Not completed'}
- **Shapes Detection:** {'✅ Completed' if project['shapes_detection_completed'] else '❌ Not completed'}
- **UML Extraction:** {'✅ Completed' if project['uml_extraction_completed'] else '❌ Not completed'}
- **PlantUML Generation:** {'✅ Completed' if project['plantuml_generated'] else '❌ Not completed'}
- **Code Generation:** {'✅ Completed' if project['code_generated'] else '❌ Not completed'}

## Files Included
- `original_{project['image_filename']}` - Original uploaded image
"""

        if project.get('uml_data'):
            report_content += "- `uml_data.json` - Extracted UML structure data\n"
            
        if project.get('plantuml_code'):
            report_content += "- `diagram.puml` - PlantUML diagram code\n"
            
        if project.get('generated_code'):
            language = project.get('code_language', 'Unknown')
            extension = 'py' if language.lower() == 'python' else 'java' if language.lower() == 'java' else 'txt'
            report_content += f"- `generated_code.{extension}` - Generated {language} code\n"

        report_content += """
## About CodeMorph
CodeMorph is an AI-powered UML diagram processor that converts handwritten diagrams into digital formats using:
- YOLO models for object detection
- Google Gemini AI for intelligent analysis
- PlantUML for diagram generation
- Code generation in multiple programming languages

---
*Generated by CodeMorph Diagram Processor*
"""

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
            
        logging.info(f"Created project report: {report_path}")
        
    except Exception as e:
        logging.error(f"Error creating project report: {e}")

def create_project_metadata(project, metadata_path):
    """Create a JSON metadata file with all project information"""
    try:
        metadata = {
            'project_info': {
                'id': project['id'],
                'name': project['project_name'],
                'created_at': project['created_at'],
                'last_modified': project['last_modified'],
                'status': project['status']
            },
            'completion_status': {
                'text_detection_completed': project['text_detection_completed'],
                'shapes_detection_completed': project['shapes_detection_completed'],
                'uml_extraction_completed': project['uml_extraction_completed'],
                'plantuml_generated': project['plantuml_generated'],
                'code_generated': project['code_generated']
            },
            'generated_content': {
                'has_uml_data': bool(project.get('uml_data')),
                'has_plantuml_code': bool(project.get('plantuml_code')),
                'has_generated_code': bool(project.get('generated_code')),
                'code_language': project.get('code_language')
            },
            'export_info': {
                'exported_at': datetime.now().isoformat(),
                'exported_by': 'CodeMorph Diagram Processor',
                'version': '1.0'
            }
        }
        
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
            
        logging.info(f"Created project metadata: {metadata_path}")
        
    except Exception as e:
        logging.error(f"Error creating project metadata: {e}")

@app.route('/api/projects/export-all', methods=['GET'])
@login_required
def export_all_projects():
    """Export all user projects as a single zip file"""
    try:
        # Get all user projects
        projects = get_user_projects(current_user.id, limit=100)  # Increased limit for bulk export
        
        if not projects:
            return jsonify({'success': False, 'error': 'No projects to export'})
        
        # Create temp directory that we'll manage manually
        import tempfile
        import shutil
        temp_dir = tempfile.mkdtemp()
        
        try:
            bulk_folder = os.path.join(temp_dir, f"CodeMorph_All_Projects_{current_user.username}")
            os.makedirs(bulk_folder, exist_ok=True)
            
            # Process each project
            project_summaries = []
            for project in projects:
                # Get full project data
                full_project = get_project_by_id(project['id'], current_user.id)
                if not full_project:
                    continue
                    
                # Create individual project folder (sanitize folder name)
                project_folder_name = f"Project_{project['id']}_{project['project_name'].replace(' ', '_').replace('/', '_').replace('\\', '_')}"
                project_folder = os.path.join(bulk_folder, project_folder_name)
                os.makedirs(project_folder, exist_ok=True)
                
                # Copy original image if exists
                if os.path.exists(full_project['image_path']):
                    original_image_name = f"original_{full_project['image_filename']}"
                    original_image_path = os.path.join(project_folder, original_image_name)
                    shutil.copy2(full_project['image_path'], original_image_path)
                
                # Save project data files
                if full_project.get('uml_data'):
                    uml_file_path = os.path.join(project_folder, 'uml_data.json')
                    try:
                        uml_data = json.loads(full_project['uml_data']) if isinstance(full_project['uml_data'], str) else full_project['uml_data']
                        with open(uml_file_path, 'w', encoding='utf-8') as f:
                            json.dump(uml_data, f, indent=2, ensure_ascii=False)
                    except Exception as e:
                        logging.warning(f"Error saving UML data for project {project['id']}: {e}")
                
                if full_project.get('plantuml_code'):
                    plantuml_file_path = os.path.join(project_folder, 'diagram.puml')
                    with open(plantuml_file_path, 'w', encoding='utf-8') as f:
                        f.write(full_project['plantuml_code'])
                
                if full_project.get('generated_code') and full_project.get('code_language'):
                    language = full_project['code_language'].lower()
                    extension = 'py' if language == 'python' else 'java' if language == 'java' else 'txt'
                    code_file_path = os.path.join(project_folder, f'generated_code.{extension}')
                    with open(code_file_path, 'w', encoding='utf-8') as f:
                        f.write(full_project['generated_code'])
                
                # Create individual project report
                report_path = os.path.join(project_folder, 'project_report.md')
                create_project_report(full_project, report_path)
                
                # Create project metadata
                metadata_path = os.path.join(project_folder, 'project_metadata.json')
                create_project_metadata(full_project, metadata_path)
                
                # Add to summary
                project_summaries.append({
                    'id': project['id'],
                    'name': project['project_name'],
                    'status': project['status'],
                    'progress': project['progress_percentage'],
                    'created': project['created_at'],
                    'folder': project_folder_name
                })
            
            # Create overall summary report
            create_bulk_export_summary(project_summaries, bulk_folder, current_user.username)
            
            # Create the bulk zip file with proper temporary file handling
            zip_filename = f"CodeMorph_All_Projects_{current_user.username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            
            # Create a named temporary file for the zip
            zip_fd, zip_path = tempfile.mkstemp(suffix='.zip', prefix='codemorph_bulk_export_')
            
            try:
                with os.fdopen(zip_fd, 'wb') as zip_file:
                    with zipfile.ZipFile(zip_file, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zipf:
                        for root, dirs, files in os.walk(bulk_folder):
                            for file in files:
                                file_path = os.path.join(root, file)
                                arcname = os.path.relpath(file_path, temp_dir)
                                zipf.write(file_path, arcname)
                
                logging.info(f"Created bulk export zip: {zip_path}")
                
                # Verify the zip file was created and has content
                if not os.path.exists(zip_path) or os.path.getsize(zip_path) == 0:
                    raise Exception("Bulk zip file was not created properly")
                
                # Log the export activity
                log_user_activity(current_user.id, 'bulk_project_export', f'Exported all {len(projects)} projects')
                
                # Send the zip file
                def cleanup():
                    """Clean up temporary files after sending"""
                    try:
                        if os.path.exists(zip_path):
                            os.unlink(zip_path)
                        if os.path.exists(temp_dir):
                            shutil.rmtree(temp_dir)
                    except Exception as e:
                        logging.warning(f"Bulk export cleanup error: {e}")
                
                # Send file and schedule cleanup
                response = send_file(
                    zip_path,
                    as_attachment=True,
                    download_name=zip_filename,
                    mimetype='application/zip'
                )
                
                # Add cleanup after response
                @response.call_on_close
                def cleanup_files():
                    cleanup()
                
                return response
                
            except Exception as zip_error:
                # Clean up the zip file descriptor if there was an error
                try:
                    os.close(zip_fd)
                except:
                    pass
                if os.path.exists(zip_path):
                    os.unlink(zip_path)
                raise zip_error
                
        finally:
            # Clean up the bulk folder
            if os.path.exists(temp_dir):
                try:
                    shutil.rmtree(temp_dir)
                except Exception as cleanup_error:
                    logging.warning(f"Error cleaning up bulk temp directory: {cleanup_error}")
            
    except Exception as e:
        logging.error(f"Error in bulk export: {str(e)}")
        import traceback
        logging.error(f"Traceback: {traceback.format_exc()}")
        return jsonify({'success': False, 'error': f'Bulk export failed: {str(e)}'})

def create_bulk_export_summary(project_summaries, bulk_folder, username):
    """Create a summary report for bulk export"""
    try:
        summary_content = f"""# CodeMorph Bulk Export Summary

## User Information
- **Username:** {username}
- **Export Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- **Total Projects:** {len(project_summaries)}

## Projects Overview

| Project ID | Project Name | Status | Progress | Created Date | Folder |
|------------|-------------|--------|----------|--------------|---------|
"""
        
        for project in project_summaries:
            summary_content += f"| {project['id']} | {project['name']} | {project['status']} | {project['progress']}% | {project['created'][:10]} | {project['folder']} |\n"
        
        summary_content += f"""

## Export Contents
Each project folder contains:
- Original uploaded image
- UML data (JSON format) - if extracted
- PlantUML diagram code - if generated
- Generated code files - if created
- Individual project report
- Project metadata

## Statistics
- **Completed Projects:** {len([p for p in project_summaries if p['progress'] == 100])}
- **In Progress:** {len([p for p in project_summaries if 0 < p['progress'] < 100])}
- **Just Uploaded:** {len([p for p in project_summaries if p['progress'] == 0])}

---
*Generated by CodeMorph Diagram Processor*
*Export contains {len(project_summaries)} projects for user: {username}*
"""
        
        summary_path = os.path.join(bulk_folder, 'EXPORT_SUMMARY.md')
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write(summary_content)
            
        logging.info(f"Created bulk export summary: {summary_path}")
        
    except Exception as e:
        logging.error(f"Error creating bulk export summary: {e}")

def create_admin_project_report(project, report_path):
    """Create an admin project report"""
    try:
        content = f"""# Admin Project Export Report

## Project Information
- **Project ID:** {project['id']}
- **Project Name:** {project['project_name']}
- **Owner:** {project['username']} (User ID: {project['user_id']})
- **Created:** {project['created_at']}
- **Last Modified:** {project['last_modified']}
- **Status:** {project['status']}

## Processing Progress
- **Text Detection:** {'✅ Completed' if project['text_detection_completed'] else '❌ Not completed'}
- **Shapes Detection:** {'✅ Completed' if project['shapes_detection_completed'] else '❌ Not completed'}
- **UML Extraction:** {'✅ Completed' if project['uml_extraction_completed'] else '❌ Not completed'}
- **PlantUML Generation:** {'✅ Completed' if project['plantuml_generated'] else '❌ Not completed'}
- **Code Generation:** {'✅ Completed' if project['code_generated'] else '❌ Not completed'}
- **SOLID Analysis:** {'✅ Completed' if project['solid_analysis_completed'] else '❌ Not completed'}

## Generated Assets
- **Original Image:** {project['image_filename']}
- **UML Data:** {'Available' if project.get('uml_data') else 'Not generated'}
- **PlantUML Code:** {'Available' if project.get('plantuml_code') else 'Not generated'}
- **Generated Code:** {f"Available ({project.get('code_language', 'Unknown')})" if project.get('generated_code') else 'Not generated'}
- **SOLID Analysis:** {'Available' if project.get('solid_analysis_data') else 'Not generated'}

## Admin Notes
- **Export Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- **Exported By:** Admin Dashboard
- **Export Type:** Single Project Export

---
*This report was generated by the CodeMorph Admin Dashboard*
*All project data and assets are included in this export package*
"""
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(content)
            
        logging.info(f"Created admin project report: {report_path}")
        
    except Exception as e:
        logging.error(f"Error creating admin project report: {e}")

# Admin Routes - Secure Access Only

@app.route('/admin')
@admin_required
def admin_dashboard():
    """Admin dashboard - only accessible to administrators"""
    try:
        # Get system statistics
        stats = get_system_stats(current_user.id)
        
        # Get all users
        users, total_users = get_all_users(current_user.id)
        
        # Log admin access
        log_user_activity(current_user.id, 'admin_access', 'Accessed admin dashboard')
        
        return render_template('admin.html', stats=stats, users=users, total_users=total_users)
    except Exception as e:
        logging.error(f"Error loading admin dashboard: {str(e)}")
        flash('Error loading admin dashboard', 'error')
        return redirect(url_for('index'))

@app.route('/admin/stats')
@admin_required
def admin_stats():
    """Get system statistics (AJAX endpoint)"""
    try:
        stats = get_system_stats(current_user.id)
        return jsonify({'success': True, 'stats': stats})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/users/toggle', methods=['POST'])
@admin_required
def admin_toggle_user():
    """Toggle user status (activate/deactivate/promote/demote)"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        action = data.get('action')
        
        if not user_id or not action:
            return jsonify({'success': False, 'error': 'Missing user_id or action'})
        
        success, message = toggle_user_status(current_user.id, user_id, action)
        
        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message})
            
    except Exception as e:
        logging.error(f"Error toggling user status: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/users/delete', methods=['POST'])
@admin_required
def admin_delete_user():
    """Delete a user account"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        
        if not user_id:
            return jsonify({'success': False, 'error': 'Missing user_id'})
        
        success, message = delete_user_account(current_user.id, user_id)
        
        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message})
            
    except Exception as e:
        logging.error(f"Error deleting user: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/create-admin', methods=['POST'])
@admin_required
def admin_create_admin():
    """Create a new admin user"""
    try:
        data = request.get_json()
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        
        if not all([username, email, password]):
            return jsonify({'success': False, 'error': 'All fields are required'})
        
        if len(password) < 6:
            return jsonify({'success': False, 'error': 'Password must be at least 6 characters'})
        
        success, result = create_admin_user(username, email, password)
        
        if success:
            log_user_activity(current_user.id, 'admin_action', f'Created admin user: {username}')
            return jsonify({'success': True, 'message': f'Admin user {username} created successfully'})
        else:
            return jsonify({'success': False, 'error': result})
            
    except Exception as e:
        logging.error(f"Error creating admin user: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/users/<int:user_id>/projects')
@admin_required
def admin_user_projects(user_id):
    """View projects for a specific user (admin only)"""
    try:
        # Get user info
        target_user = get_user_by_id(user_id)
        if not target_user:
            flash('User not found', 'error')
            return redirect(url_for('admin_dashboard'))
        
        # Get user's projects
        projects = get_user_projects_admin(current_user.id, user_id)
        
        # Log admin access
        log_user_activity(current_user.id, 'admin_access', f'Viewed projects for user: {target_user.username}')
        
        return render_template('admin_user_projects.html', 
                             target_user=target_user, 
                             projects=projects)
    except Exception as e:
        logging.error(f"Error loading user projects for admin: {str(e)}")
        flash('Error loading user projects', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/projects')
@admin_required
def admin_all_projects():
    """View all projects in the system (admin only)"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = 20
        
        # Get all projects
        projects, total = get_all_projects_admin(current_user.id, page, per_page)
        
        # Calculate pagination
        total_pages = (total + per_page - 1) // per_page
        
        # Log admin access
        log_user_activity(current_user.id, 'admin_access', f'Viewed all projects (page {page})')
        
        return render_template('admin_all_projects.html', 
                             projects=projects, 
                             total=total,
                             page=page,
                             total_pages=total_pages,
                             per_page=per_page)
    except Exception as e:
        logging.error(f"Error loading all projects for admin: {str(e)}")
        flash('Error loading projects', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/projects/<int:project_id>')
@admin_required
def admin_view_project(project_id):
    """View detailed project information (admin only)"""
    try:
        # Get project details
        project = get_project_by_id_admin(current_user.id, project_id)
        
        if not project:
            flash('Project not found', 'error')
            return redirect(url_for('admin_all_projects'))
        
        # Log admin access
        log_user_activity(current_user.id, 'admin_access', f'Viewed project details: {project["project_name"]} (ID: {project_id})')
        
        return render_template('admin_project_details.html', project=project)
    except Exception as e:
        logging.error(f"Error loading project details for admin: {str(e)}")
        flash('Error loading project details', 'error')
        return redirect(url_for('admin_all_projects'))

@app.route('/admin/projects/<int:project_id>/delete', methods=['POST'])
@admin_required
def admin_delete_project(project_id):
    """Delete a project (admin only)"""
    try:
        success, message = delete_project_admin(current_user.id, project_id)
        
        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message})
            
    except Exception as e:
        logging.error(f"Error deleting project for admin: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/projects/<int:project_id>/export')
@admin_required
def admin_export_project(project_id):
    """Export a project (admin only)"""
    try:
        # Get project details
        project = get_project_by_id_admin(current_user.id, project_id)
        
        if not project:
            return jsonify({'success': False, 'error': 'Project not found'})
        
        # Log admin action
        log_user_activity(current_user.id, 'admin_action', f'Exported project: {project["project_name"]} (ID: {project_id})')
        
        # Reuse the existing export functionality but modify the filename
        temp_dir = tempfile.mkdtemp()
        
        try:
            # Create project folder
            project_folder_name = f"Admin_Export_Project_{project_id}_{project['project_name'].replace(' ', '_')}"
            project_folder = os.path.join(temp_dir, project_folder_name)
            os.makedirs(project_folder, exist_ok=True)
            
            # Copy original image if exists
            if os.path.exists(project['image_path']):
                original_image_name = f"original_{project['image_filename']}"
                original_image_path = os.path.join(project_folder, original_image_name)
                shutil.copy2(project['image_path'], original_image_path)
            
            # Save project data files
            if project.get('uml_data'):
                uml_file_path = os.path.join(project_folder, 'uml_data.json')
                try:
                    uml_data = json.loads(project['uml_data']) if isinstance(project['uml_data'], str) else project['uml_data']
                    with open(uml_file_path, 'w', encoding='utf-8') as f:
                        json.dump(uml_data, f, indent=2, ensure_ascii=False)
                except Exception as e:
                    logging.warning(f"Error saving UML data for project {project_id}: {e}")
            
            if project.get('plantuml_code'):
                plantuml_file_path = os.path.join(project_folder, 'diagram.puml')
                with open(plantuml_file_path, 'w', encoding='utf-8') as f:
                    f.write(project['plantuml_code'])
            
            if project.get('generated_code') and project.get('code_language'):
                language = project['code_language'].lower()
                extension = 'py' if language == 'python' else 'java' if language == 'java' else 'txt'
                code_file_path = os.path.join(project_folder, f'generated_code.{extension}')
                with open(code_file_path, 'w', encoding='utf-8') as f:
                    f.write(project['generated_code'])
            
            # Create admin export report
            report_path = os.path.join(project_folder, 'admin_export_report.md')
            create_admin_project_report(project, report_path)
            
            # Create zip file
            zip_filename = f"Admin_Export_{project['username']}_{project['project_name']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            zip_fd, zip_path = tempfile.mkstemp(suffix='.zip', prefix='admin_project_export_')
            
            try:
                with os.fdopen(zip_fd, 'wb') as zip_file:
                    with zipfile.ZipFile(zip_file, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zipf:
                        for root, dirs, files in os.walk(project_folder):
                            for file in files:
                                file_path = os.path.join(root, file)
                                arcname = os.path.relpath(file_path, temp_dir)
                                zipf.write(file_path, arcname)
                
                def cleanup():
                    try:
                        if os.path.exists(zip_path):
                            os.unlink(zip_path)
                        if os.path.exists(temp_dir):
                            shutil.rmtree(temp_dir)
                    except Exception as e:
                        logging.warning(f"Admin export cleanup error: {e}")
                
                response = send_file(
                    zip_path,
                    as_attachment=True,
                    download_name=zip_filename,
                    mimetype='application/zip'
                )
                
                @response.call_on_close
                def cleanup_files():
                    cleanup()
                
                return response
                
            except Exception as zip_error:
                try:
                    os.close(zip_fd)
                except:
                    pass
                if os.path.exists(zip_path):
                    os.unlink(zip_path)
                raise zip_error
                
        finally:
            if os.path.exists(temp_dir):
                try:
                    shutil.rmtree(temp_dir)
                except Exception as cleanup_error:
                    logging.warning(f"Error cleaning up admin export temp directory: {cleanup_error}")
            
    except Exception as e:
        logging.error(f"Error in admin project export: {str(e)}")
        return jsonify({'success': False, 'error': f'Export failed: {str(e)}'})

if __name__ == '__main__':
    # Check if models exist (same paths as try_model.py)
    text_model_path = r"C:\Users\Lenovo\Documents\Yolo_words\my_model\train\weights\best.pt"
    shapes_model_path = r"C:\Users\Lenovo\Documents\yolo\my_model\train\weights\best.pt"
    
    if not os.path.exists(text_model_path):
        print(f"Warning: Text model not found at {text_model_path}")
    if not os.path.exists(shapes_model_path):
        print(f"Warning: Shapes model not found at {shapes_model_path}")
    
    print("All models initialized successfully" if processor.gemini_extractor else "Warning: Gemini API not available")
    app.run(debug=True, host='0.0.0.0', port=5000) 