# UML Diagram Processor - Web Application

A modern web application that processes handwritten UML diagrams using computer vision and AI, converting them into various digital formats.

## 🚀 Features

- **Image Upload**: Drag & drop or click to upload handwritten UML diagrams
- **Computer Vision Detection**: YOLO models for text and shape detection
- **Multiple Output Formats**:
  - JSON structured data
  - PlantUML diagrams
  - Python/Java code generation
- **Smart Refactoring**: AI-powered design pattern application
- **Modern UI**: Responsive Bootstrap design with real-time feedback

## 📋 Prerequisites

- Python 3.8 or higher
- Google Gemini API key
- YOLO model weights (trained models)

## 🛠️ Installation

1. **Clone or navigate to the project directory**
   ```bash
   cd C:\Users\Lenovo\Desktop\grad
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up API key**
   - Ensure `api.env` contains your Gemini API key:
   ```
   GEMINI_API_KEY=your_api_key_here
   ```

4. **Verify model paths**
   - Text model: `C:\Users\Lenovo\Documents\Yolo_words\my_model\train\weights\best.pt`
   - Shapes model: `C:\Users\Lenovo\Documents\yolo\my_model\train\weights\best.pt`

## 🚀 Running the Application

1. **Start the web server**
   ```bash
   python web_app.py
   ```

2. **Open your browser**
   - Navigate to: `http://localhost:5000`
   - Or: `http://127.0.0.1:5000`

## 💻 Usage

### Basic Workflow

1. **Upload Image**
   - Click the upload area or drag & drop an image
   - Supported formats: PNG, JPG, JPEG, GIF
   - Maximum size: 16MB

2. **Object Detection (Optional)**
   - Adjust confidence threshold (0.1 - 0.9)
   - Click "Detect Text" or "Detect Shapes"
   - View detection results with bounding boxes

3. **Extract UML Data**
   - Click "Extract UML (AI)" to analyze the diagram
   - AI will extract classes, attributes, methods, and relationships
   - Results displayed in editable JSON format

4. **Generate Outputs**
   - **PlantUML**: Generate visual diagrams
   - **Code**: Create Python or Java classes
   - **Refactoring**: Apply design patterns for better structure

### Advanced Features

- **JSON Editing**: Modify extracted UML data directly in the browser
- **Save Changes**: Update the internal data model with your edits
- **Copy Code**: One-click copying of generated code
- **Real-time Feedback**: Progress indicators and status updates

## 🏗️ Architecture

### Backend (Flask)
- **API Endpoints**: RESTful design for all operations
- **Model Integration**: YOLO and Gemini AI services
- **File Management**: Secure upload handling
- **Code Generation**: Python/Java class creation

### Frontend (HTML/CSS/JS)
- **Responsive Design**: Bootstrap 5 with custom styling
- **Interactive UI**: Drag & drop, real-time updates
- **Modern Components**: Modals, alerts, progress bars
- **Syntax Highlighting**: Code display with Prism.js

### Key Components

```
grad/
├── web_app.py              # Flask backend application
├── templates/
│   └── index.html          # Main web interface
├── static/
│   ├── css/style.css       # Custom styling
│   └── js/app.js          # Frontend JavaScript
├── gemini_Integration.py   # AI text extraction
├── refactoring_integration.py # UML refactoring
├── uploads/               # Uploaded images
└── requirements.txt       # Dependencies
```

## 🔧 API Endpoints

- `GET /` - Main application page
- `POST /api/upload` - Image upload
- `POST /api/detect/<type>` - Object detection (text/shapes)
- `POST /api/extract-uml` - UML data extraction
- `POST /api/generate-plantuml` - PlantUML generation
- `POST /api/generate-code` - Code generation
- `POST /api/refactor-uml` - Design pattern application

## 🎨 UI Features

### Modern Design Elements
- **Gradient backgrounds** and **hover effects**
- **Smooth animations** and **transitions**
- **Custom scrollbars** and **syntax highlighting**
- **Responsive layout** for all screen sizes

### User Experience
- **Drag & drop** file upload
- **Real-time progress** indicators
- **Auto-dismissing alerts** with status updates
- **Tabbed results** view (JSON/PlantUML/Code)

## 🔍 Troubleshooting

### Common Issues

1. **Models not loading**
   - Check YOLO model paths in `web_app.py`
   - Ensure model files exist and are accessible

2. **Gemini API errors**
   - Verify API key in `api.env`
   - Check internet connection
   - Ensure sufficient API quota

3. **Upload failures**
   - Check file format (PNG, JPG, JPEG, GIF only)
   - Verify file size (max 16MB)
   - Ensure `uploads/` directory exists

### Performance Tips

- Use images with clear, well-drawn UML diagrams
- Adjust confidence threshold for better detection
- Ensure good lighting and contrast in source images

## 🆚 Desktop vs Web Version

### Advantages of Web Version
- **Cross-platform compatibility**
- **No installation required** for end users
- **Modern, responsive interface**
- **Real-time collaboration potential**
- **Cloud deployment ready**

### Migration from Desktop
- All core functionality preserved
- Enhanced user interface
- Better error handling and feedback
- Improved scalability

## 🚀 Deployment

For production deployment:

1. **Set Flask environment**
   ```bash
   export FLASK_ENV=production
   ```

2. **Use production server**
   ```bash
   pip install gunicorn
   gunicorn -w 4 web_app:app
   ```

3. **Configure reverse proxy** (nginx/Apache)
4. **Set up SSL/HTTPS**
5. **Configure environment variables**

## 📈 Future Enhancements

- User authentication and session management
- Database integration for project storage
- Real-time collaboration features
- Additional programming language support
- Advanced diagram types (sequence, activity, etc.)
- Cloud storage integration

## 🤝 Contributing

1. Fork the repository
2. Create feature branch
3. Commit changes
4. Submit pull request

## 📄 License

This project is licensed under the MIT License.

---

**Enjoy creating professional UML diagrams from your sketches! 🎨➡️💻** 