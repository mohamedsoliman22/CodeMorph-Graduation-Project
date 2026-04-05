// UML Diagram Processor - Frontend JavaScript

class UMLProcessor {
    constructor() {
        this.apiBase = window.location.origin;
        this.currentImagePath = null;
        this.currentUMLData = null;
        this.currentProjectId = null; // Track current project
        this.confidenceThreshold = 0.5;
        this.loadingModal = null;
        
        // Detection state management
        this.isDetecting = false;
        this.lastDetectionTime = 0;
        this.detectionTimeout = null;
        this.activeController = null;
    }

    init() {
        // Initialize loading modal with more robust error handling
        try {
            const loadingModalElement = document.getElementById('loadingModal');
            if (loadingModalElement && window.bootstrap) {
                this.loadingModal = new bootstrap.Modal(loadingModalElement, {
                    backdrop: 'static',
                    keyboard: false
                });
                console.log('Loading modal initialized successfully');
            } else {
                console.error('Bootstrap or modal element not found');
            }
        } catch (error) {
            console.error('Error initializing modal:', error);
        }
        
        this.setupEventListeners();
        this.setupDragAndDrop();
        this.hideAllSections();
        
        // Check if we're resuming a project
        this.checkForResumeProject();
    }

    setupEventListeners() {
        // Image upload
        document.getElementById('imageInput').addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                this.uploadImage(e.target.files[0]);
            }
        });

        document.getElementById('uploadArea').addEventListener('click', () => {
            document.getElementById('imageInput').click();
        });

        // Detection buttons with debouncing
        document.getElementById('detectTextBtn').addEventListener('click', () => {
            this.handleDetectionClick('text');
        });

        document.getElementById('detectShapesBtn').addEventListener('click', () => {
            this.handleDetectionClick('shapes');
        });

        // Processing buttons
        document.getElementById('extractUMLBtn').addEventListener('click', () => {
            this.extractUML();
        });

        document.getElementById('refactorBtn').addEventListener('click', () => {
            this.refactorUML();
        });

        document.getElementById('generatePlantUMLBtn').addEventListener('click', () => {
            this.generatePlantUML();
        });

        document.getElementById('generateCodeBtn').addEventListener('click', () => {
            const language = document.getElementById('languageSelect').value;
            this.generateCode(language);
        });

        // View switching
        document.getElementById('jsonViewBtn').addEventListener('click', () => {
            this.switchView('json');
        });

        document.getElementById('plantumlViewBtn').addEventListener('click', () => {
            this.switchView('plantuml');
        });

        document.getElementById('codeViewBtn').addEventListener('click', () => {
            this.switchView('code');
        });

        // Utility buttons
        document.getElementById('saveJsonBtn').addEventListener('click', () => {
            this.saveJsonChanges();
        });

        document.getElementById('copyCodeBtn').addEventListener('click', () => {
            this.copyCode();
        });

        // SOLID Analysis button
        document.getElementById('solidAnalysisBtn').addEventListener('click', () => {
            this.analyzeSolid();
        });
    }

    setupDragAndDrop() {
        const uploadArea = document.getElementById('uploadArea');

        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            uploadArea.addEventListener(eventName, this.preventDefaults, false);
        });

        ['dragenter', 'dragover'].forEach(eventName => {
            uploadArea.addEventListener(eventName, () => {
                uploadArea.classList.add('dragover');
            }, false);
        });

        ['dragleave', 'drop'].forEach(eventName => {
            uploadArea.addEventListener(eventName, () => {
                uploadArea.classList.remove('dragover');
            }, false);
        });

        uploadArea.addEventListener('drop', (e) => {
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                this.uploadImage(files[0]);
            }
        }, false);
    }

    preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    async uploadImage(file) {
        if (!this.validateFile(file)) return;

        this.showLoading('Uploading image...', 'Processing your file...');

        const formData = new FormData();
        formData.append('image', file);

        try {
            const response = await fetch(`${this.apiBase}/api/upload`, {
                method: 'POST',
                body: formData
            });

            const result = await response.json();

            if (result.success) {
                this.currentImagePath = result.image_path;
                this.currentProjectId = result.project_id; // Store project ID
                this.displayImage(result.image_data, 'original');
                this.showImageSection();
                this.showControlsSection();
                this.resetResults();
                
                // Show success message with project info
                if (result.project_name) {
                    this.showAlert(`Image uploaded successfully! Project "${result.project_name}" created.`, 'success');
                } else {
                    this.showAlert('Image uploaded successfully!', 'success');
                }
            } else {
                this.showAlert('Upload failed: ' + result.error, 'danger');
            }
        } catch (error) {
            this.showAlert('Upload failed: ' + error.message, 'danger');
        } finally {
            this.hideLoading();
        }
    }

    validateFile(file) {
        const validTypes = ['image/jpeg', 'image/jpg', 'image/png'];
        const maxSize = 16 * 1024 * 1024; // 16MB

        if (!validTypes.includes(file.type)) {
            this.showAlert('Please select a valid image file (PNG, JPG, JPEG)', 'warning');
            return false;
        }

        if (file.size > maxSize) {
            this.showAlert('File size must be less than 16MB', 'warning');
            return false;
        }

        return true;
    }

    handleDetectionClick(type) {
        // Prevent multiple simultaneous detection requests
        if (this.isDetecting) {
            console.log(`Detection already in progress, ignoring ${type} request`);
            this.showAlert('Detection already in progress. Please wait...', 'warning');
            return;
        }

        // Debouncing - prevent rapid successive clicks
        const now = Date.now();
        if (now - this.lastDetectionTime < 2000) { // 2 second cooldown
            console.log(`Detection cooldown active, ignoring ${type} request`);
            this.showAlert('Please wait before starting another detection', 'info');
            return;
        }

        this.lastDetectionTime = now;
        this.detectObjects(type);
    }

    async detectObjects(type) {
        console.log(`Detection requested for type: ${type}`);
        console.log(`Current image path: ${this.currentImagePath}`);
        console.log(`API Base URL: ${this.apiBase}`);
        console.log(`Detection state: isDetecting=${this.isDetecting}`);
        
        // Set detection state
        this.isDetecting = true;
        
        try {
            // Basic validation
            if (!this.currentImagePath) {
                this.showAlert('Please upload an image first', 'warning');
                console.error('No image path available for detection');
                return;
            }

            // Validate detection type
            if (!['text', 'shapes'].includes(type)) {
                this.showAlert('Invalid detection type', 'danger');
                console.error(`Invalid detection type: ${type}`);
                return;
            }
            
            console.log(`Starting ${type} detection process...`);

            // Cancel any previous detection
            if (this.activeController) {
                this.activeController.abort();
                console.log('Cancelled previous detection request');
            }

            // Disable detection buttons during processing
            this.setDetectionButtonsState(false);

            // Enhanced loading with better progress messages
            this.showLoading(`Detecting ${type}...`, 'Loading models and processing image...');

            // Enhanced retry mechanism with better feedback
            const maxRetries = 3; // Increased retries
            let lastError = null;

            for (let attempt = 1; attempt <= maxRetries; attempt++) {
                try {
                    console.log(`Detection attempt ${attempt}/${maxRetries} for ${type}`);
                    
                    // Update loading message for retries
                    if (attempt > 1) {
                        this.updateLoadingMessage(`Retrying ${type} detection...`, `Attempt ${attempt}/${maxRetries} - Please wait...`);
                    }
                    
                    // Progressive timeout reduction
                    const timeoutDuration = attempt === 1 ? 60000 : (attempt === 2 ? 45000 : 30000);
                    
                    // Create new controller for this attempt
                    this.activeController = new AbortController();
                    const timeoutId = setTimeout(() => {
                        console.log(`Detection timeout after ${timeoutDuration/1000}s`);
                        this.activeController.abort();
                    }, timeoutDuration);

                    const requestBody = {
                        image_path: this.currentImagePath,
                        type: type,
                        project_id: this.currentProjectId
                    };
                    console.log('Sending request with body:', requestBody);

                    const fetchUrl = `${this.apiBase}/api/detect`;
                    console.log(`Making request to: ${fetchUrl}`);

                    const response = await fetch(fetchUrl, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify(requestBody),
                        signal: this.activeController.signal
                    });

                    clearTimeout(timeoutId);
                    console.log('Response status:', response.status);
                    console.log('Response headers:', Object.fromEntries(response.headers.entries()));

                    if (!response.ok) {
                        const errorText = await response.text();
                        console.error('Response error text:', errorText);
                        throw new Error(`HTTP ${response.status}: ${response.statusText} - ${errorText}`);
                    }

                    const result = await response.json();
                    console.log('Detection result:', result);

                    if (result.success) {
                        this.displayImage(result.annotated_image, 'detected');
                        this.displayDetectionInfo(result.detections, result.detection_type);
                        
                        const objectCount = result.detections ? result.detections.length : 0;
                        const processingTime = result.processing_time || result.api_processing_time || 0;
                        
                        // Enhanced success message with performance info
                        let successMsg = `✅ ${type} detection completed! Found ${objectCount} objects`;
                        if (processingTime > 0) {
                            successMsg += ` in ${processingTime}s`;
                        }
                        if (result.performance_info?.image_resized) {
                            successMsg += ` (image optimized)`;
                        }
                        successMsg += `. Now you can extract UML data!`;
                        
                        this.showAlert(successMsg, 'success');
                        console.log(`✅ Detection successful: ${objectCount} objects found in ${processingTime}s`);
                        
                        // Enable Extract UML button after successful detection
                        this.enableExtractButton();
                        
                        return; // Success, exit retry loop
                    } else {
                        lastError = new Error(result.error || 'Unknown detection error');
                        console.warn(`❌ Detection attempt ${attempt} failed: ${lastError.message}`);
                        
                        if (attempt < maxRetries) {
                            // Progressive wait time: 2s, 4s, 6s
                            const waitTime = 2000 * attempt;
                            this.updateLoadingMessage('⏳ Preparing retry...', `Waiting ${waitTime/1000}s before next attempt`);
                            await new Promise(resolve => setTimeout(resolve, waitTime));
                            continue;
                        }
                    }
                } catch (error) {
                    lastError = error;
                    console.error(`❌ Detection attempt ${attempt} failed:`, error);
                    
                    if (error.name === 'AbortError') {
                        lastError = new Error(`⏱️ Detection timed out after ${timeoutDuration/1000}s. This may happen when models are loading for the first time.`);
                        console.log('Detection was aborted (timeout or cancelled)');
                    }
                    
                    if (attempt < maxRetries && error.name !== 'AbortError') {
                        // Progressive wait time for errors
                        const waitTime = 2000 * attempt;
                        this.updateLoadingMessage('🔄 Connection failed, retrying...', `Waiting ${waitTime/1000}s before next attempt`);
                        await new Promise(resolve => setTimeout(resolve, waitTime));
                        continue;
                    }
                }
            }

            // All attempts failed
            const errorMessage = lastError ? lastError.message : 'Detection failed after multiple attempts';
            this.showAlert(`❌ Detection failed: ${errorMessage}`, 'danger');
            console.error('❌ All detection attempts failed:', lastError);

        } finally {
            // Always reset state regardless of success/failure
            this.isDetecting = false;
            this.activeController = null;
            this.setDetectionButtonsState(true);
            this.hideLoading();
            console.log('Detection process completed, state reset');
        }
    }

    async extractUML() {
        if (!this.currentImagePath) {
            this.showAlert('Please upload an image first', 'warning');
            return;
        }

        // Disable extract button during processing
        this.disableExtractButton();
                    this.showLoading('Extracting UML...', 'Analyzing class diagram');

        try {
            const response = await fetch(`${this.apiBase}/api/extract-uml`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    image_path: this.currentImagePath,
                    project_id: this.currentProjectId
                })
            });

            const result = await response.json();

            if (result.success) {
                this.currentUMLData = result.uml_data;
                this.displayJSON(result.uml_data);
                this.showResultsSection();
                this.enableProcessingButtons();
                this.switchView('json');
                this.showAlert('UML data extracted successfully!', 'success');
            } else {
                this.showAlert('UML extraction failed: ' + result.error, 'danger');
                // Re-enable extract button on failure
                this.enableExtractButton();
            }
        } catch (error) {
            this.showAlert('UML extraction failed: ' + error.message, 'danger');
            // Re-enable extract button on error
            this.enableExtractButton();
        } finally {
            this.hideLoading();
        }
    }

    async refactorUML() {
        if (!this.currentUMLData) {
            this.showAlert('Please extract UML data first', 'warning');
            return;
        }

        this.showLoading('Applying refactoring...', 'Analyzing design patterns...');

        try {
            const response = await fetch(`${this.apiBase}/api/refactor-uml`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    uml_data: this.currentUMLData
                })
            });

            const result = await response.json();

            if (result.success) {
                console.log('Original UML Data:', this.currentUMLData);
                console.log('Refactored UML Data:', result.refactored_data);
                console.log('Refactored data has classes:', result.refactored_data?.classes?.length || 0);
                console.log('Refactored data has relations:', result.refactored_data?.relations?.length || 0);
                console.log('Refactored data has relationships:', result.refactored_data?.relationships?.length || 0);
                
                // Validate refactored data before replacing current data
                if (result.refactored_data && result.refactored_data.classes) {
                    this.currentUMLData = result.refactored_data;
                    this.displayJSON(result.refactored_data);
                } else {
                    console.warn('Refactored data is missing classes, keeping original data');
                    this.showAlert('Warning: Refactoring completed but data structure may be incomplete', 'warning');
                }
                
                // Show design pattern popup
                const patternUsed = result.design_pattern_used || 'Design pattern applied successfully';
                this.showDesignPatternModal(patternUsed);
                
                this.showAlert('UML refactoring applied successfully!', 'success');
            } else {
                this.showAlert('Refactoring failed: ' + result.error, 'danger');
            }
        } catch (error) {
            this.showAlert('Refactoring failed: ' + error.message, 'danger');
        } finally {
            this.hideLoading();
        }
    }

    async analyzeSolid() {
        if (!this.currentUMLData) {
            this.showAlert('Please extract UML data first', 'warning');
            return;
        }

        // Debug logging to understand data structure
        console.log('Current UML Data for SOLID analysis:', this.currentUMLData);
        console.log('UML Data has classes:', this.currentUMLData.classes?.length || 0);
        console.log('UML Data has relations:', this.currentUMLData.relations?.length || 0);
        console.log('UML Data has relationships:', this.currentUMLData.relationships?.length || 0);

        // Performance monitoring
        const startTime = performance.now();
        this.showLoading('Analyzing SOLID Principles...', 'Evaluating design quality...');

        try {
            const response = await fetch(`${this.apiBase}/api/analyze-solid`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    uml_data: this.currentUMLData,
                    project_id: this.currentProjectId
                })
            });

            const result = await response.json();

            if (result.success) {
                const endTime = performance.now();
                const duration = Math.round(endTime - startTime);
                
                this.displaySolidAnalysis(result.analysis);
                this.showAlert(`SOLID analysis completed in ${duration}ms!`, 'success');
                
                // Log performance (optional)
                console.log(`SOLID Analysis Performance: ${duration}ms`);
            } else {
                console.error('SOLID analysis error details:', result);
                this.showAlert('SOLID analysis failed: ' + result.error, 'danger');
            }
        } catch (error) {
            console.error('SOLID analysis exception:', error);
            this.showAlert('SOLID analysis failed: ' + error.message, 'danger');
            // Hide loading modal on error
            this.hideLoading();
        }
        // Note: Loading modal is hidden in displaySolidAnalysis for success case
    }

    async generatePlantUML(textOnly = false) {
        if (!this.currentUMLData) {
            this.showAlert('Please extract UML data first', 'warning');
            return;
        }

        const mode = textOnly ? 'text only' : 'with image';
        this.showLoading(`Generating PlantUML (${mode})...`, 'Creating diagram...');

        try {
            const response = await fetch(`${this.apiBase}/api/generate-plantuml`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    uml_data: this.currentUMLData,
                    text_only: textOnly,
                    project_id: this.currentProjectId
                })
            });

            const result = await response.json();

            if (result.success) {
                console.log('PlantUML generation successful:', result);
                console.log('Diagram URL:', result.diagram_url);
                console.log('PlantUML Code:', result.plantuml_code);
                
                this.displayPlantUML(result.plantuml_code, result.diagram_url);
                this.switchView('plantuml');
                
                // Messages removed - just display the results without popups
            } else {
                console.error('PlantUML generation failed:', result);
                this.showAlert('PlantUML generation failed: ' + result.error, 'danger');
            }
        } catch (error) {
            console.error('PlantUML generation error:', error);
            this.showAlert('PlantUML generation failed: ' + error.message, 'danger');
        } finally {
            // Small delay to ensure UI updates complete before hiding modal
            setTimeout(() => {
                this.hideLoading();
            }, 100);
        }
    }

    async generateCode(language) {
        if (!this.currentUMLData) {
            this.showAlert('Please extract UML data first', 'warning');
            return;
        }

        this.showLoading(`Generating ${language} code...`, 'Creating class files...');

        try {
            const response = await fetch(`${this.apiBase}/api/generate-code`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    uml_data: this.currentUMLData,
                    language: language,
                    project_id: this.currentProjectId
                })
            });

            const result = await response.json();

            if (result.success) {
                this.displayCode(result.code, result.language);
                this.switchView('code');
                this.showAlert(`${language} code generated successfully!`, 'success');
            } else {
                this.showAlert('Code generation failed: ' + result.error, 'danger');
            }
        } catch (error) {
            this.showAlert('Code generation failed: ' + error.message, 'danger');
        } finally {
            // Small delay to ensure UI updates complete before hiding modal
            setTimeout(() => {
                this.hideLoading();
            }, 100);
        }
    }

    displayImage(imageData, type) {
        const img = document.getElementById(type === 'original' ? 'originalImage' : 'detectedImage');
        img.src = imageData;
        img.classList.add('fade-in');
    }

    displayDetectionInfo(detections, type) {
        const infoDiv = document.getElementById('detectionInfo');
        const count = detections.length;
        const avgConfidence = detections.length > 0 ? 
            (detections.reduce((sum, det) => sum + det.confidence, 0) / count).toFixed(2) : 0;
        
        infoDiv.innerHTML = `
            <strong>${type.charAt(0).toUpperCase() + type.slice(1)} Detection Results:</strong><br>
            Objects found: ${count} | Average confidence: ${avgConfidence}
        `;
        infoDiv.classList.add('fade-in');
    }

    displayJSON(data) {
        const jsonContent = document.getElementById('jsonContent');
        jsonContent.textContent = JSON.stringify(data, null, 2);
        jsonContent.classList.add('fade-in');
        
        // Enable JSON editing
        this.makeJSONEditable();
        
        // Trigger syntax highlighting
        if (window.Prism) {
            window.Prism.highlightElement(jsonContent);
        }
    }

    displayPlantUML(code, diagramUrl) {
        const codeElement = document.getElementById('plantUMLCode');
        const diagramElement = document.getElementById('plantUMLDiagram');
        
        codeElement.textContent = code;
        
        if (diagramUrl) {
            console.log('Loading PlantUML diagram from URL:', diagramUrl);
            
            // Add error handling for image loading
            diagramElement.onload = () => {
                console.log('PlantUML diagram loaded successfully');
                diagramElement.style.display = 'block';
                diagramElement.classList.add('fade-in');
            };
            
            diagramElement.onerror = () => {
                console.error('Failed to load PlantUML diagram from:', diagramUrl);
                diagramElement.style.display = 'none';
                
                // Show error message
                const errorDiv = document.createElement('div');
                errorDiv.className = 'alert alert-warning mt-2';
                errorDiv.innerHTML = `
                    <i class="bi bi-exclamation-triangle"></i> 
                    Diagram could not be displayed. The PlantUML code is available on the left.
                    <br><small>URL: ${diagramUrl}</small>
                `;
                
                // Insert error message after the diagram element
                const parent = diagramElement.parentNode;
                const existingError = parent.querySelector('.alert-warning');
                if (existingError) {
                    existingError.remove();
                }
                parent.insertBefore(errorDiv, diagramElement.nextSibling);
            };
            
            diagramElement.src = diagramUrl;
        } else {
            console.warn('No diagram URL provided');
            diagramElement.style.display = 'none';
            
            // Info message removed - just hide the diagram element
        }
        
        codeElement.classList.add('fade-in');
        
        if (window.Prism) {
            window.Prism.highlightElement(codeElement);
        }
    }

    displayCode(code, language) {
        const codeElement = document.getElementById('generatedCode');
        const languageElement = document.getElementById('codeLanguage');
        
        codeElement.textContent = code;
        languageElement.innerHTML = `<i class="bi bi-code"></i> Generated ${language} Code`;
        
        // Update syntax highlighting class
        codeElement.className = `language-${language.toLowerCase()}`;
        
        codeElement.classList.add('fade-in');
        
        if (window.Prism) {
            window.Prism.highlightElement(codeElement);
        }
    }

    displaySolidAnalysis(analysis) {
        // Use requestAnimationFrame for smoother DOM updates
        requestAnimationFrame(() => {
            this.updateSolidScores(analysis);
            this.renderPrinciplesAnalysis(analysis);
            this.showSolidModal();
            
            // Ensure loading modal is hidden after SOLID modal is shown
            setTimeout(() => {
                this.hideLoading();
            }, 200); // Small delay to ensure modal is fully shown
        });
    }
    
    updateSolidScores(analysis) {
        // Batch DOM updates for better performance
        const scoreElement = document.getElementById('solidScoreText');
        const circleElement = document.getElementById('solidScoreCircle');
        const adherencesElement = document.getElementById('adherencesBadge');
        const violationsElement = document.getElementById('violationsBadge');
        
        scoreElement.textContent = `${Math.round(analysis.overall_score)}%`;
        circleElement.style.setProperty('--progress', `${analysis.overall_score * 3.6}deg`);
        adherencesElement.textContent = `${analysis.total_adherences} Adherences`;
        violationsElement.textContent = `${analysis.total_violations} Violations`;
    }
    
    renderPrinciplesAnalysis(analysis) {
        const principlesContainer = document.getElementById('principlesAnalysis');
        
        // Use DocumentFragment for efficient DOM manipulation
        const fragment = document.createDocumentFragment();
        
        const principles = [
            { key: 'SRP', icon: 'person-circle' },
            { key: 'OCP', icon: 'unlock' },
            { key: 'LSP', icon: 'arrow-up-square' },
            { key: 'ISP', icon: 'grid-1x2' },
            { key: 'DIP', icon: 'arrow-down-up' }
        ];
        
        principles.forEach(principle => {
            const data = analysis.principles[principle.key];
            const card = this.createPrincipleCard(principle.key, data, principle.icon);
            fragment.appendChild(card);
        });
        
        // Single DOM update
        principlesContainer.innerHTML = '';
        principlesContainer.appendChild(fragment);
    }
    
    showSolidModal() {
        // Lazy load modal if not already initialized
        let modal = this.solidModal;
        if (!modal) {
            modal = new bootstrap.Modal(document.getElementById('solidAnalysisModal'), {
                backdrop: true,
                keyboard: true
            });
            this.solidModal = modal;
            
            // Add event listener to ensure loading modal is hidden when SOLID modal is closed
            document.getElementById('solidAnalysisModal').addEventListener('hidden.bs.modal', () => {
                console.log('SOLID modal closed, forcing loading modal hide');
                this.forceHideLoading();
            });
        }
        modal.show();
    }

    forceHideLoading() {
        console.log('forceHideLoading() called - aggressive modal cleanup');
        
        try {
            // Multiple methods to ensure loading modal is hidden
            if (this.loadingModal) {
                this.loadingModal.hide();
            }
            
            // Direct DOM manipulation as backup
            const loadingElement = document.getElementById('loadingModal');
            if (loadingElement) {
                loadingElement.classList.remove('show', 'fade');
                loadingElement.style.display = 'none';
                loadingElement.setAttribute('aria-hidden', 'true');
                loadingElement.removeAttribute('aria-modal');
            }
            
            // Remove all modal backdrops
            document.querySelectorAll('.modal-backdrop').forEach(backdrop => {
                if (backdrop.classList.contains('show')) {
                    // Only remove backdrops that are showing (not from other modals)
                    const parentModal = backdrop.previousElementSibling;
                    if (!parentModal || parentModal.id === 'loadingModal') {
                        backdrop.remove();
                    }
                }
            });
            
            // Clean up body classes if no other modals are open
            const visibleModals = document.querySelectorAll('.modal.show:not(#loadingModal)');
            if (visibleModals.length === 0) {
                document.body.classList.remove('modal-open');
                document.body.style.paddingRight = '';
                document.body.style.overflow = '';
            }
            
        } catch (error) {
            console.error('Error in forceHideLoading:', error);
        }
    }
    
    createPrincipleCard(key, data, icon) {
        const card = document.createElement('div');
        card.className = 'principle-card';
        
        const statusClass = data.adherent ? 'adhered' : 'violated';
        const statusIcon = data.adherent ? 'check-circle-fill text-success' : 'x-circle-fill text-danger';
        const statusText = data.adherent ? 'ADHERED' : 'VIOLATED';
        
        card.innerHTML = `
            <div class="principle-header ${statusClass}">
                <div class="d-flex align-items-center">
                    <i class="bi bi-${icon} fs-4 me-3"></i>
                    <div>
                        <h5 class="mb-1">${key} - ${data.name}</h5>
                        <small class="text-muted">${data.description}</small>
                    </div>
                </div>
                <div class="text-end">
                    <div class="d-flex align-items-center">
                        <i class="bi bi-${statusIcon} fs-5 me-2"></i>
                        <span class="badge ${data.adherent ? 'bg-success' : 'bg-danger'}">${statusText}</span>
                    </div>
                    <small class="text-muted">Score: ${data.score.toFixed(0)}%</small>
                </div>
            </div>
            <div class="principle-body">
                ${this.createPrincipleContent(data)}
            </div>
        `;
        
        return card;
    }
    
    createPrincipleContent(data) {
        // Use array for better performance than string concatenation
        const content = [];
        
        // Show violations (limit to 3 for performance)
        if (data.violations && data.violations.length > 0) {
            content.push('<h6 class="text-danger"><i class="bi bi-exclamation-triangle"></i> Violations:</h6>');
            data.violations.slice(0, 3).forEach(violation => {
                const severityBadge = violation.severity === 'high' ? 'danger' : 
                                    violation.severity === 'medium' ? 'warning' : 'info';
                content.push(`
                    <div class="violation-item">
                        <div class="d-flex justify-content-between align-items-start">
                            <div>
                                <strong>${this.escapeHtml(violation.class || violation.classes || 'Unknown')}</strong>
                                <p class="mb-0 small">${this.escapeHtml(violation.issue)}</p>
                            </div>
                            <span class="badge bg-${severityBadge}">${violation.severity}</span>
                        </div>
                    </div>
                `);
            });
            if (data.violations.length > 3) {
                content.push(`<p class="small text-muted">... and ${data.violations.length - 3} more violations</p>`);
            }
        }
        
        // Show adherent classes (limit display)
        if (data.adherent_classes && data.adherent_classes.length > 0) {
            content.push('<h6 class="text-success"><i class="bi bi-check2-circle"></i> Well-designed classes:</h6>');
            const displayClasses = data.adherent_classes.slice(0, 5).map(cls => this.escapeHtml(cls)).join(', ');
            content.push(`<div class="adherence-item">${displayClasses}</div>`);
            if (data.adherent_classes.length > 5) {
                content.push(`<p class="small text-muted">... and ${data.adherent_classes.length - 5} more classes</p>`);
            }
        }
        
        // Show good practices (limit to 2)
        if (data.adherent_patterns && data.adherent_patterns.length > 0) {
            content.push('<h6 class="text-success"><i class="bi bi-check2-circle"></i> Good practices:</h6>');
            data.adherent_patterns.slice(0, 2).forEach(pattern => {
                content.push(`<div class="adherence-item">${this.escapeHtml(pattern)}</div>`);
            });
        }
        
        if (data.good_practices && data.good_practices.length > 0) {
            content.push('<h6 class="text-success"><i class="bi bi-check2-circle"></i> Dependencies on abstractions:</h6>');
            data.good_practices.slice(0, 2).forEach(practice => {
                content.push(`<div class="adherence-item">${this.escapeHtml(practice)}</div>`);
            });
        }
        
        // Show inheritance chains (limit display)
        if (data.inheritance_chains && data.inheritance_chains.length > 0) {
            content.push('<h6 class="text-info"><i class="bi bi-diagram-3"></i> Inheritance chains:</h6>');
            const displayChains = data.inheritance_chains.slice(0, 3).map(chain => this.escapeHtml(chain)).join(', ');
            content.push(`<div class="adherence-item">${displayChains}</div>`);
        }
        
        // Show top recommendations only
        if (data.recommendations && data.recommendations.length > 0) {
            content.push('<h6 class="text-primary"><i class="bi bi-lightbulb"></i> Top Recommendations:</h6>');
            content.push('<ul class="small">');
            data.recommendations.slice(0, 2).forEach(rec => {
                content.push(`<li>${this.escapeHtml(rec)}</li>`);
            });
            content.push('</ul>');
        }
        
        return content.length > 0 ? content.join('') : '<p class="text-muted">No specific issues or recommendations for this principle.</p>';
    }
    
    escapeHtml(text) {
        // Simple HTML escaping for security and performance
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    makeJSONEditable() {
        const jsonContent = document.getElementById('jsonContent');
        jsonContent.contentEditable = true;
        jsonContent.style.outline = 'none';
        
        // Enable save button
        document.getElementById('saveJsonBtn').disabled = false;
        
        jsonContent.addEventListener('input', () => {
            // You could add real-time JSON validation here
        });
    }

    saveJsonChanges() {
        const jsonContent = document.getElementById('jsonContent');
        const jsonText = jsonContent.textContent;
        
        try {
            const parsedJson = JSON.parse(jsonText);
            this.currentUMLData = parsedJson;
            this.showAlert('JSON changes saved successfully!', 'success');
        } catch (error) {
            this.showAlert('Invalid JSON format. Please check your syntax.', 'danger');
        }
    }

    copyCode() {
        const codeElement = document.getElementById('generatedCode');
        const text = codeElement.textContent;
        
        navigator.clipboard.writeText(text).then(() => {
            this.showAlert('Code copied to clipboard!', 'success');
        }).catch(() => {
            // Fallback for older browsers
            const textArea = document.createElement('textarea');
            textArea.value = text;
            document.body.appendChild(textArea);
            textArea.select();
            document.execCommand('copy');
            document.body.removeChild(textArea);
            this.showAlert('Code copied to clipboard!', 'success');
        });
    }

    switchView(viewType) {
        // Hide all views
        document.querySelectorAll('.result-view').forEach(view => {
            view.style.display = 'none';
        });

        // Show selected view
        const targetView = document.getElementById(`${viewType}View`);
        if (targetView) {
            targetView.style.display = 'block';
            targetView.classList.add('fade-in');
        }

        // Update button states
        document.querySelectorAll('[id$="ViewBtn"]').forEach(btn => {
            btn.classList.remove('btn-primary');
            btn.classList.add('btn-outline-secondary');
        });

        const activeBtn = document.getElementById(`${viewType}ViewBtn`);
        if (activeBtn) {
            activeBtn.classList.remove('btn-outline-secondary');
            activeBtn.classList.add('btn-primary');
        }
    }

    showImageSection() {
        const section = document.getElementById('imageSection');
        section.style.display = 'block';
        section.classList.add('fade-in');
    }

    showControlsSection() {
        const section = document.getElementById('controlsSection');
        section.style.display = 'block';
        section.classList.add('fade-in');
    }

    showResultsSection() {
        const section = document.getElementById('resultsSection');
        section.style.display = 'block';
        section.classList.add('fade-in');
    }

    enableProcessingButtons() {
        document.getElementById('generatePlantUMLBtn').disabled = false;
        document.getElementById('generateCodeBtn').disabled = false;
        document.getElementById('refactorBtn').disabled = false;
        document.getElementById('solidAnalysisBtn').disabled = false;
    }

    setDetectionButtonsState(enabled) {
        const textBtn = document.getElementById('detectTextBtn');
        const shapesBtn = document.getElementById('detectShapesBtn');
        
        if (textBtn) {
            textBtn.disabled = !enabled;
            if (enabled) {
                textBtn.classList.remove('btn-secondary');
                textBtn.classList.add('btn-outline-primary');
            } else {
                textBtn.classList.remove('btn-outline-primary');
                textBtn.classList.add('btn-secondary');
            }
        }
        
        if (shapesBtn) {
            shapesBtn.disabled = !enabled;
            if (enabled) {
                shapesBtn.classList.remove('btn-secondary');
                shapesBtn.classList.add('btn-outline-info');
            } else {
                shapesBtn.classList.remove('btn-outline-info');
                shapesBtn.classList.add('btn-secondary');
            }
        }
        
        console.log(`Detection buttons ${enabled ? 'enabled' : 'disabled'}`);
    }

    enableExtractButton() {
        const extractBtn = document.getElementById('extractUMLBtn');
        const helpText = document.getElementById('extractHelpText');
        
        extractBtn.disabled = false;
        extractBtn.classList.add('btn-pulse'); // Add visual feedback
        
        if (helpText) {
            helpText.textContent = 'Ready! Click to extract UML structure';
            helpText.className = 'text-success d-block mt-1 fw-bold';
        }
        
        console.log('Extract UML button enabled after successful detection');
    }

    disableExtractButton() {
        const extractBtn = document.getElementById('extractUMLBtn');
        const helpText = document.getElementById('extractHelpText');
        
        extractBtn.disabled = true;
        extractBtn.classList.remove('btn-pulse');
        
        if (helpText) {
            helpText.textContent = 'Complete detection first to enable this step';
            helpText.className = 'text-muted d-block mt-1';
        }
        
        console.log('Extract UML button disabled');
    }

    resetResults() {
        this.currentUMLData = null;
        document.getElementById('resultsSection').style.display = 'none';
        
        // Disable processing buttons (after UML extraction)
        document.getElementById('generatePlantUMLBtn').disabled = true;
        document.getElementById('generateCodeBtn').disabled = true;
        document.getElementById('refactorBtn').disabled = true;
        document.getElementById('solidAnalysisBtn').disabled = true;
        document.getElementById('saveJsonBtn').disabled = true;
        
        // Disable extract UML button (needs detection first)
        this.disableExtractButton();
        
        // Clear detection results
        document.getElementById('detectedImage').src = '';
        document.getElementById('detectionInfo').innerHTML = '';
        
        // Reset detection state
        this.isDetecting = false;
        if (this.activeController) {
            this.activeController.abort();
            this.activeController = null;
        }
        this.setDetectionButtonsState(true);
        
        console.log('Results and detection state reset');
    }

    showProgress(message) {
        const progress = document.getElementById('uploadProgress');
        progress.style.display = 'block';
        progress.querySelector('.progress-bar').style.width = '100%';
    }

    hideProgress() {
        const progress = document.getElementById('uploadProgress');
        setTimeout(() => {
            progress.style.display = 'none';
            progress.querySelector('.progress-bar').style.width = '0%';
        }, 500);
    }

    showLoading(title, subtitle = '') {
        document.getElementById('loadingMessage').textContent = title;
        document.getElementById('loadingSubtext').textContent = subtitle;
        this.loadingModal.show();
    }

    updateLoadingMessage(title, subtitle = '') {
        console.log(`Updating loading modal: ${title} - ${subtitle}`);
        if (document.getElementById('loadingMessage')) {
            document.getElementById('loadingMessage').textContent = title;
        }
        if (document.getElementById('loadingSubtext')) {
            document.getElementById('loadingSubtext').textContent = subtitle;
        }
    }

    hideLoading() {
        console.log('hideLoading() called');
        
        try {
            // Primary method
            if (this.loadingModal) {
                console.log('Using Bootstrap modal hide method');
                this.loadingModal.hide();
            } else {
                console.log('loadingModal not available, using fallback');
            }
            
            // Aggressive fallback methods
            setTimeout(() => {
                const loadingElement = document.getElementById('loadingModal');
                if (loadingElement) {
                    console.log('Applying fallback modal hiding');
                    
                    // Remove all modal-related classes and attributes
                    loadingElement.classList.remove('show', 'fade');
                    loadingElement.style.display = 'none';
                    loadingElement.setAttribute('aria-hidden', 'true');
                    loadingElement.removeAttribute('aria-modal');
                    
                    // Remove all backdrops
                    document.querySelectorAll('.modal-backdrop').forEach(backdrop => {
                        backdrop.remove();
                    });
                    
                    // Clean up body
                    document.body.classList.remove('modal-open');
                    document.body.style.paddingRight = '';
                    document.body.style.overflow = '';
                }
            }, 50);
            
        } catch (error) {
            console.error('Error hiding loading modal:', error);
            
            // Emergency nuclear option
            setTimeout(() => {
                console.log('Emergency modal cleanup');
                const loadingElement = document.getElementById('loadingModal');
                if (loadingElement) {
                    loadingElement.style.display = 'none !important';
                    loadingElement.classList.remove('show', 'fade');
                    loadingElement.setAttribute('aria-hidden', 'true');
                }
                
                // Remove all possible modal effects
                document.body.classList.remove('modal-open');
                document.body.style.paddingRight = '';
                document.body.style.overflow = '';
                
                document.querySelectorAll('.modal-backdrop').forEach(backdrop => {
                    backdrop.remove();
                });
            }, 100);
        }
    }

    showAlert(message, type) {
        const alertContainer = document.getElementById('alertContainer');
        
        const alertElement = document.createElement('div');
        alertElement.className = `alert alert-${type} alert-dismissible fade show`;
        alertElement.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        alertContainer.appendChild(alertElement);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            if (alertElement.parentNode) {
                alertElement.remove();
            }
        }, 5000);
    }

    showDesignPatternModal(patternInfo) {
        // Create modal HTML
        const modalHTML = `
            <div class="modal fade" id="designPatternModal" tabindex="-1" aria-labelledby="designPatternModalLabel" aria-hidden="true">
                <div class="modal-dialog modal-lg">
                    <div class="modal-content">
                        <div class="modal-header bg-success text-white">
                            <h5 class="modal-title" id="designPatternModalLabel">
                                <i class="bi bi-lightbulb"></i> Design Pattern Applied
                            </h5>
                            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Close"></button>
                        </div>
                        <div class="modal-body">
                            <div class="d-flex align-items-start">
                                <div class="flex-shrink-0">
                                    <i class="bi bi-award text-success" style="font-size: 2rem;"></i>
                                </div>
                                <div class="flex-grow-1 ms-3">
                                    <h6 class="fw-bold text-success mb-2">Refactoring Complete!</h6>
                                    <div class="alert alert-light border border-success">
                                        <p class="mb-0" style="white-space: pre-line;">${patternInfo}</p>
                                    </div>
                                    <div class="mt-3">
                                        <small class="text-muted">
                                            <i class="bi bi-info-circle"></i> 
                                            Your UML diagram has been enhanced with this design pattern to improve maintainability and flexibility.
                                        </small>
                                    </div>
                                </div>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-success" data-bs-dismiss="modal">
                                <i class="bi bi-check2"></i> Got it!
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;

        // Remove existing modal if any
        const existingModal = document.getElementById('designPatternModal');
        if (existingModal) {
            existingModal.remove();
        }

        // Add modal to body
        document.body.insertAdjacentHTML('beforeend', modalHTML);

        // Show modal
        const modal = new bootstrap.Modal(document.getElementById('designPatternModal'));
        modal.show();

        // Auto-remove modal from DOM after it's hidden
        document.getElementById('designPatternModal').addEventListener('hidden.bs.modal', () => {
            document.getElementById('designPatternModal').remove();
        });
    }

    hideAllSections() {
        // Hide all sections
        document.querySelectorAll('.result-view').forEach(view => {
            view.style.display = 'none';
        });
    }

    checkForResumeProject() {
        const resumeData = sessionStorage.getItem('resumeProject');
        if (resumeData) {
            try {
                const projectData = JSON.parse(resumeData);
                this.resumeProject(projectData);
                sessionStorage.removeItem('resumeProject'); // Clear after use
            } catch (error) {
                console.error('Error resuming project:', error);
            }
        }
    }
    
    resumeProject(projectData) {
        console.log('Resuming project:', projectData);
        
        // Set project data
        this.currentProjectId = projectData.project_id;
        this.currentImagePath = projectData.image_path;
        
        // Load and display the image
        if (projectData.project && projectData.project.image_filename) {
            const imageUrl = `/uploads/${projectData.project.image_filename}`;
            this.displayImageFromUrl(imageUrl, 'original');
            this.showImageSection();
            this.showControlsSection();
        }
        
        // If UML data exists, load it
        if (projectData.uml_data) {
            this.currentUMLData = projectData.uml_data;
            this.displayJSON(projectData.uml_data);
            this.showResultsSection();
            this.enableProcessingButtons();
            this.switchView('json');
        }
        
        // Show alert about resumed project
        this.showAlert(`Project "${projectData.project.project_name}" resumed successfully!`, 'success');
    }
    
    displayImageFromUrl(imageUrl, type) {
        const img = new Image();
        img.onload = () => {
            if (type === 'original') {
                document.getElementById('originalImage').src = imageUrl;
                document.getElementById('originalImage').style.display = 'block';
                document.getElementById('uploadArea').style.display = 'none';
            } else if (type === 'detected') {
                document.getElementById('detectedImage').src = imageUrl;
                document.getElementById('detectedImage').style.display = 'block';
            }
        };
        img.onerror = () => {
            console.error('Failed to load image from URL:', imageUrl);
        };
        img.src = imageUrl;
    }
}

// Initialize the application when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.umlProcessorInstance = new UMLProcessor();
    window.umlProcessorInstance.init();
});

// Global function for PlantUML mode selection
window.generatePlantUMLMode = (mode) => {
    const processor = window.umlProcessorInstance;
    if (processor && processor.currentUMLData) {
        const textOnly = mode === 'text';
        processor.generatePlantUML(textOnly);
    } else {
        console.error('UML Processor not available or no UML data extracted');
        alert('Please extract UML data first');
    }
};