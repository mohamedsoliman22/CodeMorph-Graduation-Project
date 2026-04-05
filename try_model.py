import time
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from PIL import Image, ImageTk
import cv2
import numpy as np
import os
import logging
import json 
import base64
import io
import requests
import zlib 
import re 
from ultralytics import YOLO 

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Import the GeminiTextExtractor from your separate file
from gemini_Integration import GeminiTextExtractor
# NEW: Import the RefactoringGeminiExtractor
from refactoring_integration import RefactoringGeminiExtractor

# --- PlantUML Encoding Helper Function ---
def _encode_plantuml_char(char_val):
    """Encodes a single 6-bit value into a PlantUML custom Base64 character."""
    if char_val < 10:
        return chr(ord('0') + char_val)
    char_val -= 10
    if char_val < 26:
        return chr(ord('A') + char_val)
    char_val -= 26
    if char_val < 26:
        return chr(ord('a') + char_val)
    char_val -= 26
    if char_val == 0:
        return '-'
    if char_val == 1:
        return '_'
    return '?' 

def plantuml_encode(plantuml_text):
    """
    Encodes PlantUML text into the format expected by the PlantUML server URL.
    This involves raw deflate compression followed by a custom Base64 encoding.
    """
    utf8_bytes = plantuml_text.encode('utf-8')
    compressor = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS, zlib.DEF_MEM_LEVEL, zlib.Z_DEFAULT_STRATEGY)
    compressed_data = compressor.compress(utf8_bytes)
    compressed_data += compressor.flush() 

    result = []
    for i in range(0, len(compressed_data), 3):
        b1 = compressed_data[i]
        b2 = compressed_data[i + 1] if i + 1 < len(compressed_data) else 0
        b3 = compressed_data[i + 2] if i + 2 < len(compressed_data) else 0

        n = (b1 << 16) | (b2 << 8) | b3

        result.append(_encode_plantuml_char((n >> 18) & 0x3F))
        result.append(_encode_plantuml_char((n >> 12) & 0x3F))
        result.append(_encode_plantuml_char((n >> 6) & 0x3F))
        result.append(_encode_plantuml_char(n & 0x3F))
    
    return ''.join(result)

# --- End PlantUML Encoding Helper Function ---


class HandwrittenTextDetector:
    def __init__(self, root, text_model_path, shapes_relations_model_path):
        self.root = root
        self.root.title("Handwritten Text & UML Detector")
        self.root.geometry("1200x800") 
        
        self.yolo_text_model = YOLO(text_model_path, task='detect')
        logging.info(f"Loaded YOLO text model from: {text_model_path}")

        self.yolo_shapes_relations_model = YOLO(shapes_relations_model_path, task='detect')
        logging.info(f"Loaded YOLO shapes/relations model from: {shapes_relations_model_path}")
        
        try:
            self.gemini_extractor = GeminiTextExtractor()
            # NEW: Initialize refactoring extractor
            self.refactoring_extractor = RefactoringGeminiExtractor()
            logging.info("Gemini API initialized successfully.")
        except Exception as e:
            logging.error(f"Failed to initialize Gemini: {str(e)}")
            self.gemini_extractor = None
            self.refactoring_extractor = None # Ensure this is also None on error
            messagebox.showerror("Error", "Gemini API initialization failed. Check logs for details.")
        
        self.image_path = None
        self.original_image = None
        self.detected_image = None 
        self.detection_results = None 
        self.confidence_threshold = 0.5
        self.api_url = "http://localhost:3000/api/extract-uml" 
        self.last_extracted_uml_data = None # Stores the last successful Gemini JSON output (or edited JSON)
        self.plantuml_server_url = "http://www.plantuml.com/plantuml/img/" 
        self.current_content_type = None # Tracks what type of content is in the text_box ("json", "plantuml", "code")
        
        self.setup_ui()
        
        self.file_types = [
            ("JPEG files", "*.jpg;*.jpeg"),
            ("PNG files", "*.png"),
            ("All files", "*.*")
        ]

    def setup_ui(self):
        """Sets up the graphical user interface elements with a scrollable canvas."""
        # --- Main Canvas for Scrolling ---
        self.main_canvas = tk.Canvas(self.root)
        self.main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas_scrollbar = ttk.Scrollbar(self.root, orient=tk.VERTICAL, command=self.main_canvas.yview)
        self.canvas_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.main_canvas.configure(yscrollcommand=self.canvas_scrollbar.set)
        self.main_canvas.bind('<Configure>', lambda e: self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all")))

        # --- Frame inside the Canvas to hold all content ---
        self.scrollable_content_frame = ttk.Frame(self.main_canvas)
        self.main_canvas.create_window((0, 0), window=self.scrollable_content_frame, anchor="nw")

        self.scrollable_content_frame.bind("<Configure>", self.on_frame_configure)

        self.scrollable_content_frame.grid_columnconfigure(0, weight=1)
        self.scrollable_content_frame.grid_columnconfigure(1, weight=1)
        self.scrollable_content_frame.grid_rowconfigure(2, weight=1) 
        
        # --- Existing UI elements, now placed within scrollable_content_frame ---
        # Control Frame
        control_frame = ttk.Frame(self.scrollable_content_frame)
        control_frame.grid(row=0, column=0, columnspan=2, pady=10, sticky="ew")
        
        ttk.Button(control_frame, text="Upload Image", command=self.upload_image).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Detect Text (YOLO)", command=self.detect_text).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Detect Shapes/Relations (YOLO)", command=self.detect_shapes_relations).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Extract UML (JSON Output)", command=self.extract_uml_elements).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Render PlantUML Diagram", command=self.render_plantuml_diagram).pack(side=tk.LEFT, padx=5)
        
        # Language selection for code generation
        ttk.Label(control_frame, text="Generate Code:").pack(side=tk.LEFT, padx=5)
        self.language_var = tk.StringVar(value="Python") # Default to Python
        self.language_selector = ttk.Combobox(control_frame, textvariable=self.language_var, 
                                               values=["Python", "Java"], state="readonly", width=8)
        self.language_selector.pack(side=tk.LEFT, padx=5)
        self.language_selector.bind("<<ComboboxSelected>>", self.on_language_selected)

        self.generate_code_button = ttk.Button(control_frame, text="Generate Code", command=self.generate_code)
        self.generate_code_button.pack(side=tk.LEFT, padx=5)

        # Save Code button - now for internal saving
        self.save_code_button = ttk.Button(control_frame, text="Save JSON Edits", command=self.save_current_json_edits)
        self.save_code_button.pack(side=tk.LEFT, padx=5)
        self.save_code_button.config(state=tk.DISABLED) # Initially disabled

        # NEW BUTTON: Apply Refactoring
        self.refactor_button = ttk.Button(control_frame, text="Apply Refactoring", command=self.apply_refactoring)
        self.refactor_button.pack(side=tk.LEFT, padx=5)
        self.refactor_button.config(state=tk.DISABLED) # Initially disabled

        ttk.Label(control_frame, text="Confidence:").pack(side=tk.LEFT, padx=5)
        self.confidence_slider = ttk.Scale(control_frame, from_=0.1, to=0.9, value=0.5, 
                                            command=lambda v: setattr(self, 'confidence_threshold', float(v)))
        self.confidence_slider.pack(side=tk.LEFT, padx=5)
        
        # Image Display Frame
        image_frame = ttk.Frame(self.scrollable_content_frame)
        image_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        
        self.original_label = ttk.Label(image_frame)
        self.original_label.pack(side=tk.TOP, pady=5)
        
        self.detected_label = ttk.Label(image_frame) 
        self.detected_label.pack(side=tk.TOP, pady=5)
        
        # Results Frame
        results_frame = ttk.Frame(self.scrollable_content_frame)
        results_frame.grid(row=1, column=1, sticky="nsew", padx=10, pady=10)
        
        self.text_box_scrollbar = ttk.Scrollbar(results_frame, orient=tk.VERTICAL)
        self.text_box_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.text_box = tk.Text(results_frame, wrap=tk.WORD, yscrollcommand=self.text_box_scrollbar.set)
        self.text_box.pack(expand=True, fill=tk.BOTH)
        self.text_box.config(state=tk.DISABLED) # Make text box read-only by default
        
        self.text_box_scrollbar.config(command=self.text_box.yview)
        
        # Status Bar
        self.status_var = tk.StringVar()
        self.status_var.set("Ready")
        status_bar = ttk.Label(self.scrollable_content_frame, textvariable=self.status_var, relief=tk.SUNKEN)
        status_bar.grid(row=3, column=0, columnspan=2, sticky="ew")
        
        # Progress Bar
        self.progress = ttk.Progressbar(self.scrollable_content_frame, orient=tk.HORIZONTAL, length=100, mode='determinate')
        self.progress.grid(row=4, column=0, columnspan=2, sticky="ew", padx=10, pady=5)

    def on_frame_configure(self, event):
        """Update the scrollregion of the canvas when the frame's size changes."""
        self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all"))

    def on_language_selected(self, event):
        """Callback when a language is selected in the combobox."""
        selected_language = self.language_var.get()
        logging.info(f"Code generation language set to: {selected_language}")
        self.generate_code_button.config(text=f"Generate {selected_language} Code")

    def upload_image(self):
        """Opens a file dialog to select an image and displays it."""
        file_path = filedialog.askopenfilename(filetypes=self.file_types)
        if file_path:
            try:
                self.image_path = file_path
                self.original_image = Image.open(file_path)
                self.display_image(self.original_image, original=True)
                self.status_var.set(f"Loaded: {os.path.basename(file_path)}")
                self.detection_results = None 
                self.detected_image = None 
                self.text_box.delete(1.0, tk.END) 
                self.detected_label.config(image='') 
                self.detected_label.image = None 
                self.last_extracted_uml_data = None 
                self.save_code_button.config(state=tk.DISABLED) # Disable save button on new image
                self.refactor_button.config(state=tk.DISABLED) # Disable refactor button on new image
                self.text_box.config(state=tk.DISABLED) # Ensure text box is disabled
                self.current_content_type = None
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load image:\n{str(e)}")
                logging.error(f"Image load error: {str(e)}")

    def display_image(self, image, original=True):
        """Displays an image in the appropriate Tkinter label, resizing it to fit."""
        canvas_width = self.main_canvas.winfo_width()
        canvas_height = self.main_canvas.winfo_height()
        
        max_width = (canvas_width / 2) - 20 
        max_height = (canvas_height / 2) - 20 
        max_size = (int(max_width), int(max_height))

        display_img = image.copy()
        display_img.thumbnail(max_size, Image.LANCZOS) 
        
        photo = ImageTk.PhotoImage(display_img)
        
        if original:
            self.original_label.config(image=photo)
            self.original_label.image = photo
        else:
            self.detected_label.config(image=photo)
            self.detected_label.image = photo

    def _run_yolo_detection(self, yolo_model, status_message_prefix="Detecting..."):
        """Helper function to run YOLO detection and update UI. Returns detected boxes."""
        if not self.image_path:
            messagebox.showwarning("Warning", "Please upload an image first!")
            return False, []
            
        try:
            self.status_var.set(f"{status_message_prefix}...")
            self.progress["value"] = 0
            self.root.update_idletasks()
            
            img_cv = cv2.cvtColor(np.array(self.original_image), cv2.COLOR_RGB2BGR)
            
            results = yolo_model.predict(
                source=img_cv,
                conf=self.confidence_threshold,
                save=False,
                imgsz=640
            )
            
            self.progress["value"] = 50
            self.root.update_idletasks()
            
            if yolo_model == self.yolo_text_model:
                self.detection_results = results[0] 
            
            boxes = results[0].boxes.xyxy.cpu().numpy()
            confidences = results[0].boxes.conf.cpu().numpy() 
            classes = results[0].boxes.cls.cpu().numpy()
            
            detected_img = img_cv.copy()
            for box, conf, cls in zip(boxes, confidences, classes):
                x1, y1, x2, y2 = map(int, box)
                cv2.rectangle(detected_img, (x1, y1), (x2, y2), (0, 255, 0), 2)
                label = f"{yolo_model.names[int(cls)]} {conf:.2f}"
                cv2.putText(detected_img, label, (x1, y1 - 10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            
            self.detected_image = Image.fromarray(cv2.cvtColor(detected_img, cv2.COLOR_BGR2RGB))
            self.display_image(self.detected_image, original=False)
            
            self.status_var.set(f"{status_message_prefix} complete. Detected {len(boxes)} regions.")
            self.progress["value"] = 100
            logging.info(f"{status_message_prefix} complete. Detected {len(boxes)} regions with confidence ≥ {self.confidence_threshold}")
            return True, boxes 
            
        except Exception as e:
            messagebox.showerror("Error", f"{status_message_prefix} failed:\n{str(e)}")
            self.status_var.set(f"{status_message_prefix} failed!")
            self.progress["value"] = 0
            logging.error(f"{status_message_prefix} error: {str(e)}")
            return False, []

    def detect_text(self):
        """Triggers text detection using the primary YOLO model."""
        success, _ = self._run_yolo_detection(self.yolo_text_model, "Detecting text (YOLO)")
        self.text_box.config(state=tk.DISABLED) # Make text box read-only
        self.save_code_button.config(state=tk.DISABLED) # Disable save button
        self.refactor_button.config(state=tk.DISABLED) # Disable refactor button
        self.current_content_type = None

    def detect_shapes_relations(self):
        """Triggers shapes and relations detection using the secondary YOLO model."""
        success, _ = self._run_yolo_detection(self.yolo_shapes_relations_model, "Detecting shapes/relations (YOLO)")
        self.text_box.config(state=tk.DISABLED) # Make text box read-only
        self.save_code_button.config(state=tk.DISABLED) # Disable save button
        self.refactor_button.config(state=tk.DISABLED) # Disable refactor button
        self.current_content_type = None

    def _display_current_uml_json(self):
        """Helper to display the currently stored UML JSON data in the text box."""
        if self.last_extracted_uml_data:
            self.text_box.config(state=tk.NORMAL) # Enable editing for JSON
            self.text_box.delete(1.0, tk.END)
            pretty_json_output = json.dumps(self.last_extracted_uml_data, indent=2)
            self.text_box.insert(tk.END, pretty_json_output)
            self.status_var.set("Displaying current UML JSON data.")
            self.save_code_button.config(state=tk.NORMAL) # Enable save button
            self.refactor_button.config(state=tk.NORMAL) # Enable refactor button
            self.current_content_type = "json"
        else:
            self.text_box.config(state=tk.DISABLED) # Disable if no data
            self.text_box.delete(1.0, tk.END)
            self.text_box.insert(tk.END, "No UML data available. Please extract from image.")
            self.status_var.set("No UML data to display.")
            self.save_code_button.config(state=tk.DISABLED) # Disable save button
            self.refactor_button.config(state=tk.DISABLED) # Disable refactor button
            self.current_content_type = None

    def extract_uml_elements(self):
        """
        Extracts classified UML elements (classes and relations) from the image using the Gemini API,
        or displays existing data.
        """
        if not self.image_path:
            self.status_var.set("Please upload an image first!")
            messagebox.showwarning("Warning", "Please upload an image before extracting UML elements.")
            return
            
        if not self.gemini_extractor:
            messagebox.showerror("Error", "Gemini integration not available. Check logs for initialization errors.")
            return

        # If data is already extracted AND the current content type is JSON, just display it.
        # This prevents re-calling Gemini if the user just wants to see the JSON again after navigating away.
        if self.last_extracted_uml_data and self.current_content_type == "json":
            self._display_current_uml_json()
            self.status_var.set("Displayed existing UML JSON data.")
            self.progress["value"] = 100
            logging.info("Displayed existing UML JSON data.")
            return

        try:
            self.text_box.delete(1.0, tk.END) 
            self.status_var.set("Extracting classified UML with Gemini...")
            self.progress["value"] = 20
            self.root.update_idletasks()

            img_for_gemini = self.original_image.copy() 
            
            extracted_json_str = self.gemini_extractor.extract_uml_data(img_for_gemini)
            
            self.progress["value"] = 60
            self.status_var.set("Displaying JSON response...")
            self.root.update_idletasks()

            self.last_extracted_uml_data = json.loads(extracted_json_str)
            
            self._display_current_uml_json() # Use helper to display
            
            self.status_var.set("UML JSON extraction complete!")
            self.progress["value"] = 100
            logging.info("Gemini UML JSON extraction successful.")
            
        except json.JSONDecodeError as e:
            error_msg = f"Error: Failed to parse JSON from Gemini. The response might not be valid JSON.\nDetails: {e}\nRaw response (check logs for full): {extracted_json_str[:500]}..."
            self.text_box.delete(1.0, tk.END)
            self.text_box.insert(tk.END, f"\n{error_msg}")
            self.status_var.set("JSON parsing failed!")
            self.progress["value"] = 0
            logging.error(f"JSON parsing error: {error_msg}")
            messagebox.showerror("JSON Parsing Error", error_msg)
            self.last_extracted_uml_data = None 
            self.save_code_button.config(state=tk.DISABLED) 
            self.refactor_button.config(state=tk.DISABLED) 
            self.text_box.config(state=tk.DISABLED) 
            self.current_content_type = None
        except Exception as e:
            error_msg = f"Error during Gemini UML classification: {str(e)}"
            self.text_box.delete(1.0, tk.END)
            self.text_box.insert(tk.END, f"\n{error_msg}")
            self.status_var.set("Classification failed!")
            self.progress["value"] = 0
            logging.error(f"UML classification error: {str(e)}")
            messagebox.showerror("Processing Error", error_msg)
            self.last_extracted_uml_data = None 
            self.save_code_button.config(state=tk.DISABLED) 
            self.refactor_button.config(state=tk.DISABLED) 
            self.text_box.config(state=tk.DISABLED) 
            self.current_content_type = None

    def render_plantuml_diagram(self):
        """
        Generates PlantUML syntax from the last extracted UML data,
        sends it to the PlantUML server, and displays the rendered diagram.
        """
        if not self.last_extracted_uml_data:
            messagebox.showwarning("Warning", "Please extract UML data (JSON Output) first!")
            return
        
        self.text_box.config(state=tk.NORMAL) # Temporarily enable to clear and insert
        self.text_box.delete(1.0, tk.END) 
        self.status_var.set("Generating PlantUML code...")
        self.progress["value"] = 0
        self.root.update_idletasks()

        plantuml_code_lines = ["@startuml"]
        plantuml_code_lines.append("skinparam classAttributeIconSize 0") 

        classes = self.last_extracted_uml_data.get("classes", [])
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

        relations = self.last_extracted_uml_data.get("relations", [])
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

        self.text_box.insert(tk.END, "--- Generated PlantUML Code ---\n\n")
        self.text_box.insert(tk.END, plantuml_code)
        self.text_box.insert(tk.END, "\n\n--- Rendering Diagram ---")
        
        self.status_var.set("Encoding PlantUML for rendering...")
        self.progress["value"] = 50
        self.root.update_idletasks()

        try:
            encoded_plantuml = plantuml_encode(plantuml_code)
            diagram_url = f"{self.plantuml_server_url}{encoded_plantuml}"
            logging.info(f"PlantUML Diagram URL: {diagram_url}")

            self.status_var.set("Fetching diagram from PlantUML server...")
            self.progress["value"] = 70
            self.root.update_idletasks()

            response = requests.get(diagram_url, stream=True, timeout=30)
            response.raise_for_status() 

            image_data = response.content
            
            image_pil = Image.open(io.BytesIO(image_data))
            
            self.status_var.set("Displaying rendered diagram...")
            self.progress["value"] = 90
            self.root.update_idletasks()

            self.display_image(image_pil, original=False) 
            
            self.status_var.set("PlantUML diagram rendered successfully!")
            self.progress["value"] = 100
            logging.info("PlantUML diagram rendering complete.")
            self.save_code_button.config(state=tk.DISABLED) # Disable save button for non-JSON
            self.refactor_button.config(state=tk.DISABLED) # Disable refactor button for non-JSON
            self.text_box.config(state=tk.DISABLED) # Make text box read-only
            self.current_content_type = "plantuml"
        except requests.exceptions.RequestException as e:
            error_msg = f"Error fetching PlantUML diagram: {str(e)}\nCheck internet connection or PlantUML server."
            messagebox.showerror("PlantUML Render Error", error_msg)
            self.status_var.set("PlantUML render failed!")
            self.progress["value"] = 0
            logging.error(f"PlantUML render error: {str(e)}")
            self.save_code_button.config(state=tk.DISABLED) 
            self.refactor_button.config(state=tk.DISABLED) 
            self.text_box.config(state=tk.DISABLED) 
            self.current_content_type = None
        except Exception as e:
            error_msg = f"Error rendering PlantUML diagram: {str(e)}"
            messagebox.showerror("PlantUML Render Error", error_msg)
            self.status_var.set("PlantUML render failed!")
            self.progress["value"] = 0
            logging.error(f"PlantUML render error: {str(e)}")
            self.save_code_button.config(state=tk.DISABLED) 
            self.refactor_button.config(state=tk.DISABLED) 
            self.text_box.config(state=tk.DISABLED) 
            self.current_content_type = None

    def generate_code(self):
        """
        Generates Python or Java code based on the last extracted UML data
        and the selected language.
        """
        if not self.last_extracted_uml_data:
            messagebox.showwarning("Warning", "Please extract UML data (JSON Output) first!")
            self.save_code_button.config(state=tk.DISABLED) 
            self.refactor_button.config(state=tk.DISABLED) 
            return
        
        selected_language = self.language_var.get()

        self.text_box.config(state=tk.NORMAL) # Temporarily enable to clear and insert
        self.text_box.delete(1.0, tk.END)
        self.status_var.set(f"Generating {selected_language} code...")
        self.progress["value"] = 0
        self.root.update_idletasks()

        generated_code = ""
        if selected_language == "Python":
            generated_code = self._generate_python_code_logic()
        elif selected_language == "Java":
            generated_code = self._generate_java_code_logic()
        else:
            generated_code = f"Unsupported language: {selected_language}"
            logging.warning(generated_code)

        self.text_box.insert(tk.END, generated_code)
        
        self.status_var.set(f"{selected_language} code generated!")
        self.progress["value"] = 100
        logging.info(f"{selected_language} code generation complete.")
        self.save_code_button.config(state=tk.DISABLED) # Disable save button for non-JSON
        self.refactor_button.config(state=tk.DISABLED) # Disable refactor button for non-JSON
        self.text_box.config(state=tk.DISABLED) # Make text box read-only
        self.current_content_type = "code"

    def save_current_json_edits(self):
        """
        Saves the content of the text box to the internal self.last_extracted_uml_data
        if the content is valid JSON. This button is only enabled when JSON is displayed.
        """
        if self.current_content_type != "json":
            messagebox.showwarning("Cannot Save", "This button is for saving JSON edits. Please switch to JSON output.")
            return

        current_text_content = self.text_box.get(1.0, tk.END).strip()
        if not current_text_content:
            messagebox.showwarning("Warning", "No content to save. Text box is empty.")
            return

        try:
            parsed_content = json.loads(current_text_content)
            self.last_extracted_uml_data = parsed_content
            self.status_var.set("JSON edits saved internally!")
            messagebox.showinfo("Success", "JSON edits successfully saved internally to the application's data.")
            logging.info("JSON edits saved internally.")
        except json.JSONDecodeError as e:
            error_msg = f"Error: The content in the text box is not valid JSON.\nDetails: {e}"
            messagebox.showerror("Save Error", error_msg)
            self.status_var.set("Failed to save JSON edits.")
            logging.error(f"Failed to save JSON edits: {e}")
        except Exception as e:
            error_msg = f"An unexpected error occurred while saving JSON edits: {str(e)}"
            messagebox.showerror("Save Error", error_msg)
            self.status_var.set("Failed to save JSON edits.")
            logging.error(f"Unexpected error saving JSON: {e}")

    def apply_refactoring(self):
        """
        Sends the current UML JSON data to Gemini for refactoring and updates the display.
        Also displays a pop-up with the design pattern used.
        """
        if not self.last_extracted_uml_data:
            messagebox.showwarning("Warning", "Please extract UML data (JSON Output) first to refactor!")
            return
        
        if not self.refactoring_extractor:
            messagebox.showerror("Error", "Refactoring service not available. Check logs for initialization errors.")
            return

        self.text_box.config(state=tk.NORMAL) # Temporarily enable to clear and insert
        self.text_box.delete(1.0, tk.END)
        self.status_var.set("Applying refactoring with Gemini...")
        self.progress["value"] = 20
        self.root.update_idletasks()

        try:
            # Send the current internal UML data (which might have been edited)
            # The refactoring_extractor now returns a dict with 'refactored_uml_data' and 'design_pattern_used'
            refactored_response_dict = self.refactoring_extractor.refactor_uml_data(self.last_extracted_uml_data)
            
            # Extract the refactored UML data and the design pattern explanation
            refactored_uml_data = refactored_response_dict.get("refactored_uml_data")
            design_pattern_used = refactored_response_dict.get("design_pattern_used", "No specific pattern mentioned.")

            if not refactored_uml_data:
                raise ValueError("Refactored UML data is missing from Gemini's response.")

            self.progress["value"] = 60
            self.status_var.set("Displaying refactored JSON...")
            self.root.update_idletasks()

            # Update internal data with the refactored UML data
            self.last_extracted_uml_data = refactored_uml_data
            
            self._display_current_uml_json() # Display the new refactored JSON
            
            self.status_var.set("UML refactoring complete!")
            self.progress["value"] = 100
            logging.info("Gemini UML refactoring successful.")

            # NEW: Show pop-up with the design pattern used
            messagebox.showinfo("Refactoring Applied!", f"Refactoring complete!\n\nDesign Pattern Used:\n{design_pattern_used}")

        except ValueError as e: # Catch specific ValueError from refactoring_extractor or missing data
            error_msg = f"Refactoring failed due to invalid Gemini response: {e}"
            self.text_box.delete(1.0, tk.END)
            self.text_box.insert(tk.END, f"\n{error_msg}")
            self.status_var.set("Refactoring failed!")
            self.progress["value"] = 0
            logging.error(f"Refactoring error: {error_msg}")
            messagebox.showerror("Refactoring Error", error_msg)
            # Restore previous state if possible
            self.save_code_button.config(state=tk.NORMAL if self.current_content_type == "json" else tk.DISABLED)
            self.refactor_button.config(state=tk.NORMAL if self.current_content_type == "json" else tk.DISABLED)
            self.text_box.config(state=tk.NORMAL if self.current_content_type == "json" else tk.DISABLED)
        except Exception as e:
            error_msg = f"An unexpected error occurred during UML refactoring: {str(e)}"
            self.text_box.delete(1.0, tk.END)
            self.text_box.insert(tk.END, f"\n{error_msg}")
            self.status_var.set("Refactoring failed!")
            self.progress["value"] = 0
            logging.error(f"UML refactoring error: {str(e)}")
            messagebox.showerror("Refactoring Error", error_msg)
            # Restore previous state if possible
            self.save_code_button.config(state=tk.NORMAL if self.current_content_type == "json" else tk.DISABLED)
            self.refactor_button.config(state=tk.NORMAL if self.current_content_type == "json" else tk.DISABLED)
            self.text_box.config(state=tk.NORMAL if self.current_content_type == "json" else tk.DISABLED)


    def _generate_python_code_logic(self):
        """Internal logic to generate Python code."""
        python_code_lines = ["# Generated Python Code from UML Diagram"]
        python_code_lines.append("import abc # For Abstract Base Classes (interfaces)")
        python_code_lines.append("")

        class_names = {cls.get("name", "UnnamedClass").replace(" ", "_").replace("-", "_") for cls in self.last_extracted_uml_data.get("classes", [])}
        
        classes = self.last_extracted_uml_data.get("classes", [])
        for cls in classes:
            class_name = cls.get("name", "UnnamedClass").replace(" ", "_").replace("-", "_")
            
            parents = []
            for rel in self.last_extracted_uml_data.get("relations", []):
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

        python_code_lines.append("# --- Relations ---")
        relations = self.last_extracted_uml_data.get("relations", [])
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

    def _generate_java_code_logic(self):
        """Internal logic to generate Java code."""
        java_code_lines = ["// Generated Java Code from UML Diagram"]
        java_code_lines.append("import java.util.List;")
        java_code_lines.append("import java.util.ArrayList;")
        java_code_lines.append("")

        # Map class names to their actual names to handle inheritance correctly
        class_name_map = {cls.get("name", "UnnamedClass").replace(" ", "_").replace("-", "_"): cls.get("name", "UnnamedClass") for cls in self.last_extracted_uml_data.get("classes", [])}

        # First pass: Identify interfaces
        interfaces = set()
        for rel in self.last_extracted_uml_data.get("relations", []):
            if rel.get("type", "").lower() == "realization" or rel.get("type", "").lower() == "implements":
                target_class = rel.get("target_class", "").replace(" ", "_").replace("-", "_")
                if target_class in class_name_map:
                    interfaces.add(class_name_map[target_class])

        # Process classes
        classes = self.last_extracted_uml_data.get("classes", [])
        for cls in classes:
            class_name_raw = cls.get("name", "UnnamedClass")
            class_name_sanitized = class_name_raw.replace(" ", "_").replace("-", "_")

            # Determine inheritance (extends) and interfaces (implements)
            extends_clause = ""
            implements_clause = ""
            current_implements = []

            for rel in self.last_extracted_uml_data.get("relations", []):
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
        relations = self.last_extracted_uml_data.get("relations", [])
        for rel in relations:
            source = rel.get("source_class", "UnknownSource")
            target = rel.get("target_class", "UnknownTarget")
            rel_type = rel.get("type", "Association")
            description = rel.get("description", "")

            if rel_type.lower() == "association" or rel_type.lower() == "aggregation" or rel_type.lower() == "composition":
                java_code_lines.append(f"// {source} {rel_type} {target}")
                java_code_lines.append(f"// Consider adding an attribute in {source} like: private {target} {target.lower()};")
                # More advanced: check multiplicity for List
                # if "1..*" in description or "*" in description:
                #     java_code_lines.append(f"// or private List<{target}> {target.lower()}s = new ArrayList<>();")
            elif rel_type.lower() == "dependency":
                java_code_lines.append(f"// {source} depends on {target}")
                java_code_lines.append(f"// This might imply {target} is used as a parameter or local variable in {source}'s methods.")
            
            java_code_lines.append("")
        
        return "\n".join(java_code_lines)


if __name__ == "__main__":
    root = tk.Tk()
    try:
        text_model_path = r"C:\Users\Lenovo\Documents\Yolo_words\my_model\train\weights\best.pt" 
        shapes_relations_model_path = r"C:\Users\Lenovo\Documents\yolo\my_model\train\weights\best.pt" 
        
        app = HandwrittenTextDetector(root, text_model_path, shapes_relations_model_path)
        root.mainloop()
    except Exception as e:
        messagebox.showerror("Error", f"Failed to initialize application:\n{str(e)}")
        root.destroy()

