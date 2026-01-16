/**
 * Main application entry point
 */

import { ShadowGenerator, ShadowParams } from './shadowGenerator';

class App {
    private foregroundImg: HTMLImageElement | null = null;
    private backgroundImg: HTMLImageElement | null = null;
    private depthMapImg: HTMLImageElement | null = null;
    private generator: ShadowGenerator | null = null;

    private lastComposite: HTMLCanvasElement | null = null;
    private lastShadow: HTMLCanvasElement | null = null;
    private lastMask: HTMLCanvasElement | null = null;

    // UI Elements
    private foregroundInput: HTMLInputElement;
    private backgroundInput: HTMLInputElement;
    private depthInput: HTMLInputElement;
    private removeBgBtn: HTMLButtonElement;
    private useRembgCheckbox: HTMLInputElement;
    
    private angleSlider: HTMLInputElement;
    private elevationSlider: HTMLInputElement;
    private intensitySlider: HTMLInputElement;
    private contactSlider: HTMLInputElement;
    private blurSlider: HTMLInputElement;

    private generateBtn: HTMLButtonElement;
    private downloadCompositeBtn: HTMLButtonElement;
    private downloadShadowBtn: HTMLButtonElement;
    private downloadMaskBtn: HTMLButtonElement;

    private previewCanvas: HTMLCanvasElement;
    private shadowCanvas: HTMLCanvasElement;
    private maskCanvas: HTMLCanvasElement;
    private status: HTMLElement;

    constructor() {
        // Get DOM elements
        this.foregroundInput = document.getElementById('foreground-input') as HTMLInputElement;
        this.backgroundInput = document.getElementById('background-input') as HTMLInputElement;
        this.depthInput = document.getElementById('depth-input') as HTMLInputElement;
        this.removeBgBtn = document.getElementById('remove-bg-btn') as HTMLButtonElement;
        this.useRembgCheckbox = document.getElementById('use-rembg') as HTMLInputElement;

        this.angleSlider = document.getElementById('angle-slider') as HTMLInputElement;
        this.elevationSlider = document.getElementById('elevation-slider') as HTMLInputElement;
        this.intensitySlider = document.getElementById('intensity-slider') as HTMLInputElement;
        this.contactSlider = document.getElementById('contact-slider') as HTMLInputElement;
        this.blurSlider = document.getElementById('blur-slider') as HTMLInputElement;

        this.generateBtn = document.getElementById('generate-btn') as HTMLButtonElement;
        this.downloadCompositeBtn = document.getElementById('download-composite') as HTMLButtonElement;
        this.downloadShadowBtn = document.getElementById('download-shadow') as HTMLButtonElement;
        this.downloadMaskBtn = document.getElementById('download-mask') as HTMLButtonElement;

        this.previewCanvas = document.getElementById('preview-canvas') as HTMLCanvasElement;
        this.shadowCanvas = document.getElementById('shadow-canvas') as HTMLCanvasElement;
        this.maskCanvas = document.getElementById('mask-canvas') as HTMLCanvasElement;
        this.status = document.getElementById('status')!;

        this.setupEventListeners();
        this.updateStatus('Ready to generate shadows');
    }

    private setupEventListeners(): void {
        // File inputs
        this.foregroundInput.addEventListener('change', () => this.loadForeground());
        this.backgroundInput.addEventListener('change', () => this.loadBackground());
        this.depthInput.addEventListener('change', () => this.loadDepthMap());

        // Background removal
        this.removeBgBtn.addEventListener('click', () => {
            console.log('Remove background button clicked!');
            this.removeBackground();
        });

        // Sliders
        this.angleSlider.addEventListener('input', () => this.updateSliderValue('angle'));
        this.elevationSlider.addEventListener('input', () => this.updateSliderValue('elevation'));
        this.intensitySlider.addEventListener('input', () => this.updateSliderValue('intensity'));
        this.contactSlider.addEventListener('input', () => this.updateSliderValue('contact'));
        this.blurSlider.addEventListener('input', () => this.updateSliderValue('blur'));

        // Auto-update on slider change
        [this.angleSlider, this.elevationSlider, this.intensitySlider, this.contactSlider, this.blurSlider].forEach(
            slider => slider.addEventListener('change', () => {
                if (this.generator) {
                    this.generateShadow();
                }
            })
        );

        // Buttons
        this.generateBtn.addEventListener('click', () => this.generateShadow());
        this.downloadCompositeBtn.addEventListener('click', () => this.downloadImage('composite'));
        this.downloadShadowBtn.addEventListener('click', () => this.downloadImage('shadow'));
        this.downloadMaskBtn.addEventListener('click', () => this.downloadImage('mask'));
    }

    private updateSliderValue(slider: string): void {
        const valueElement = document.getElementById(`${slider}-value`)!;
        
        switch (slider) {
            case 'angle':
                valueElement.textContent = `${this.angleSlider.value}°`;
                break;
            case 'elevation':
                valueElement.textContent = `${this.elevationSlider.value}°`;
                break;
            case 'intensity':
                valueElement.textContent = (parseInt(this.intensitySlider.value) / 100).toFixed(2);
                break;
            case 'contact':
                valueElement.textContent = (parseInt(this.contactSlider.value) / 100).toFixed(2);
                break;
            case 'blur':
                valueElement.textContent = `${this.blurSlider.value}px`;
                break;
        }
    }

    private loadForeground(): void {
        const file = this.foregroundInput.files?.[0];
        if (!file) return;

        const nameEl = document.getElementById('foreground-name')!;
        const labelEl = document.getElementById('foreground-label')!;
        nameEl.textContent = file.name;
        labelEl.classList.add('has-file');
        
        const img = new Image();
        img.onload = () => {
            this.foregroundImg = img;
            this.removeBgBtn.disabled = false;
            this.checkReady();
        };
        img.src = URL.createObjectURL(file);
    }

    private loadBackground(): void {
        const file = this.backgroundInput.files?.[0];
        if (!file) return;

        const nameEl = document.getElementById('background-name')!;
        const labelEl = document.getElementById('background-label')!;
        nameEl.textContent = file.name;
        labelEl.classList.add('has-file');
        
        const img = new Image();
        img.onload = () => {
            this.backgroundImg = img;
            this.checkReady();
        };
        img.src = URL.createObjectURL(file);
    }

    private loadDepthMap(): void {
        const file = this.depthInput.files?.[0];
        if (!file) return;

        const nameEl = document.getElementById('depth-name')!;
        const labelEl = document.getElementById('depth-label')!;
        nameEl.textContent = file.name;
        labelEl.classList.add('has-file');
        
        const img = new Image();
        img.onload = () => {
            this.depthMapImg = img;
        };
        img.src = URL.createObjectURL(file);
    }

    private checkReady(): void {
        if (this.foregroundImg && this.backgroundImg) {
            this.generator = new ShadowGenerator(
                this.foregroundImg,
                this.backgroundImg,
                this.depthMapImg || undefined
            );
            this.generateBtn.disabled = false;
            this.updateStatus('✓ Ready to generate');
            
            // Auto-generate on first load
            this.generateShadow();
        }
    }

    private generateShadow(): void {
        if (!this.generator) {
            this.updateStatus('⚠️ Please load images first', 'error');
            return;
        }

        try {
            this.updateStatus('⚙️ Generating shadow...');

            const params: ShadowParams = {
                lightAngle: parseInt(this.angleSlider.value),
                lightElevation: parseInt(this.elevationSlider.value),
                shadowIntensity: parseInt(this.intensitySlider.value) / 100,
                contactDarkness: parseInt(this.contactSlider.value) / 100,
                maxBlur: parseInt(this.blurSlider.value)
            };

            // Use setTimeout to allow UI to update
            setTimeout(() => {
                const result = this.generator!.generate(params);

                this.lastComposite = result.composite;
                this.lastShadow = result.shadowOnly;
                this.lastMask = result.maskDebug;

                // Display results
                this.displayCanvas(this.previewCanvas, result.composite);
                this.displayCanvas(this.shadowCanvas, result.shadowOnly);
                this.displayCanvas(this.maskCanvas, result.maskDebug);

                // Enable download buttons
                this.downloadCompositeBtn.disabled = false;
                this.downloadShadowBtn.disabled = false;
                this.downloadMaskBtn.disabled = false;

                this.updateStatus('✓ Shadow generated successfully', 'success');
            }, 10);

        } catch (error) {
            console.error('Error generating shadow:', error);
            this.updateStatus(`⚠️ Error: ${error}`, 'error');
        }
    }

    private displayCanvas(target: HTMLCanvasElement, source: HTMLCanvasElement): void {
        target.width = source.width;
        target.height = source.height;
        const ctx = target.getContext('2d')!;
        ctx.drawImage(source, 0, 0);
    }

    private downloadImage(type: 'composite' | 'shadow' | 'mask'): void {
        let canvas: HTMLCanvasElement | null = null;
        let filename = '';

        switch (type) {
            case 'composite':
                canvas = this.lastComposite;
                filename = 'composite.png';
                break;
            case 'shadow':
                canvas = this.lastShadow;
                filename = 'shadow_only.png';
                break;
            case 'mask':
                canvas = this.lastMask;
                filename = 'mask_debug.png';
                break;
        }

        if (!canvas) {
            this.updateStatus('⚠️ No image to download', 'error');
            return;
        }

        canvas.toBlob((blob) => {
            if (!blob) return;
            
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            a.click();
            URL.revokeObjectURL(url);

            this.updateStatus(`✓ Downloaded ${filename}`, 'success');
        });
    }

    private async removeBackground(): Promise<void> {
        if (!this.foregroundImg) {
            this.updateStatus('⚠️ Please upload a foreground image first', 'error');
            return;
        }

        console.log('Starting background removal...');

        try {
            this.updateStatus('⚙️ Removing background...');
            this.removeBgBtn.disabled = true;
            
            // Create canvas with foreground image
            const canvas = document.createElement('canvas');
            canvas.width = this.foregroundImg.width;
            canvas.height = this.foregroundImg.height;
            const ctx = canvas.getContext('2d')!;
            ctx.drawImage(this.foregroundImg, 0, 0);
            
            console.log('Image dimensions:', canvas.width, 'x', canvas.height);
            
            // Convert to blob for API call
            const blob = await new Promise<Blob>((resolve) => {
                canvas.toBlob((b) => resolve(b!), 'image/png');
            });
            
            console.log('Blob size:', blob.size);
            
            const useRembg = this.useRembgCheckbox.checked;
            console.log('Use rembg:', useRembg);
            
            // Call Python backend for background removal
            const formData = new FormData();
            formData.append('image', blob, 'image.png');
            formData.append('use_rembg', useRembg.toString());
            
            console.log('Sending request to http://localhost:8000/remove-background');
            
            const response = await fetch('http://localhost:8000/remove-background', {
                method: 'POST',
                body: formData
            });
            
            console.log('Response status:', response.status);
            
            if (!response.ok) {
                throw new Error('Background removal failed');
            }
            
            const resultBlob = await response.blob();
            console.log('Received blob size:', resultBlob.size);
            
            const img = new Image();
            img.onload = () => {
                this.foregroundImg = img;
                this.checkReady();
                this.updateStatus('✓ Background removed successfully!', 'success');
                this.removeBgBtn.disabled = false;
                console.log('Background removal complete!');
            };
            img.src = URL.createObjectURL(resultBlob);
            
        } catch (error) {
            console.error('Error removing background:', error);
            this.updateStatus('⚠️ Background removal failed. Make sure Python server is running.', 'error');
            this.removeBgBtn.disabled = false;
        }
    }

    private updateStatus(message: string, type: 'info' | 'success' | 'error' = 'info'): void {
        const statusText = this.status.querySelector('span');
        if (statusText) {
            statusText.textContent = message;
        }
        
        this.status.className = 'status-bar';
        if (type === 'success') {
            this.status.classList.add('success');
        } else if (type === 'error') {
            this.status.classList.add('error');
        }
    }
}

// Initialize app
new App();
