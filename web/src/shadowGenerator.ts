/**
 * Realistic Shadow Generator - Core Logic
 */

export interface ShadowParams {
    lightAngle: number;       // 0-360 degrees
    lightElevation: number;   // 0-90 degrees
    shadowIntensity: number;  // 0-1
    contactDarkness: number;  // 0-1
    maxBlur: number;          // pixels
}

export class ShadowGenerator {
    private foregroundImg: HTMLImageElement;
    private backgroundImg: HTMLImageElement;
    private depthMapImg: HTMLImageElement | null = null;
    
    private foregroundCanvas: HTMLCanvasElement;
    private backgroundCanvas: HTMLCanvasElement;
    private maskCanvas: HTMLCanvasElement;

    constructor(
        foreground: HTMLImageElement,
        background: HTMLImageElement,
        depthMap?: HTMLImageElement
    ) {
        this.foregroundImg = foreground;
        this.backgroundImg = background;
        this.depthMapImg = depthMap || null;

        // Create working canvases
        this.foregroundCanvas = document.createElement('canvas');
        this.backgroundCanvas = document.createElement('canvas');
        this.maskCanvas = document.createElement('canvas');
    }

    /**
     * Generate shadow and composite image
     */
    public generate(params: ShadowParams): {
        composite: HTMLCanvasElement;
        shadowOnly: HTMLCanvasElement;
        maskDebug: HTMLCanvasElement;
    } {
        // Setup canvases
        const width = this.foregroundImg.width;
        const height = this.foregroundImg.height;

        this.foregroundCanvas.width = width;
        this.foregroundCanvas.height = height;
        this.backgroundCanvas.width = width;
        this.backgroundCanvas.height = height;
        this.maskCanvas.width = width;
        this.maskCanvas.height = height;

        // Draw images
        const fgCtx = this.foregroundCanvas.getContext('2d', { willReadFrequently: true })!;
        const bgCtx = this.backgroundCanvas.getContext('2d', { willReadFrequently: true })!;
        
        fgCtx.drawImage(this.foregroundImg, 0, 0, width, height);
        bgCtx.drawImage(this.backgroundImg, 0, 0, width, height);

        // Extract mask from foreground alpha channel
        const mask = this.extractMask(fgCtx, width, height);
        
        // Generate shadow
        const shadow = this.generateShadow(mask, params, width, height);

        // Create composite
        const composite = this.createComposite(shadow, mask, params);

        // Create debug outputs
        const shadowOnly = this.createShadowDebug(shadow);
        const maskDebug = this.createMaskDebug(mask);

        return { composite, shadowOnly, maskDebug };
    }

    /**
     * Extract alpha mask from foreground
     */
    private extractMask(ctx: CanvasRenderingContext2D, width: number, height: number): ImageData {
        const imageData = ctx.getImageData(0, 0, width, height);
        const maskData = ctx.createImageData(width, height);

        // Extract alpha channel or create mask
        for (let i = 0; i < imageData.data.length; i += 4) {
            const alpha = imageData.data[i + 3];
            // Store alpha in all channels for easier processing
            maskData.data[i] = alpha;
            maskData.data[i + 1] = alpha;
            maskData.data[i + 2] = alpha;
            maskData.data[i + 3] = 255;
        }

        return maskData;
    }

    /**
     * Generate shadow from mask
     */
    private generateShadow(
        mask: ImageData,
        params: ShadowParams,
        width: number,
        height: number
    ): ImageData {
        // Calculate shadow offset based on light angle and elevation
        const angleRad = (params.lightAngle * Math.PI) / 180;
        const elevationRad = (params.lightElevation * Math.PI) / 180;
        
        const shadowLength = 100 * (1 - elevationRad / (Math.PI / 2));
        const offsetX = Math.round(shadowLength * Math.cos(angleRad));
        const offsetY = Math.round(shadowLength * Math.sin(angleRad));

        // Create shadow canvas
        const shadowCanvas = document.createElement('canvas');
        shadowCanvas.width = width;
        shadowCanvas.height = height;
        const shadowCtx = shadowCanvas.getContext('2d', { willReadFrequently: true })!;

        // Create contact gradient
        const contactGradient = this.createContactGradient(mask, width, height);

        // Apply contact darkness to mask
        const shadowMask = shadowCtx.createImageData(width, height);
        for (let i = 0; i < mask.data.length; i += 4) {
            const maskValue = mask.data[i] / 255;
            const contactValue = contactGradient.data[i] / 255;
            const darkened = maskValue * (1 - contactValue * params.contactDarkness);
            
            shadowMask.data[i] = darkened * 255;
            shadowMask.data[i + 1] = darkened * 255;
            shadowMask.data[i + 2] = darkened * 255;
            shadowMask.data[i + 3] = 255;
        }

        // Place shadow with offset
        shadowCtx.putImageData(shadowMask, offsetX, offsetY);

        // Apply progressive blur
        const blurredShadow = this.applyProgressiveBlur(
            shadowCtx.getImageData(0, 0, width, height),
            mask,
            offsetY,
            params.maxBlur
        );

        // Apply distance falloff
        const finalShadow = this.applyDistanceFalloff(
            blurredShadow,
            mask,
            offsetY,
            height
        );

        return finalShadow;
    }

    /**
     * Create contact gradient (darker at bottom)
     */
    private createContactGradient(
        mask: ImageData,
        width: number,
        height: number
    ): ImageData {
        const gradient = new ImageData(width, height);

        // Find bottom-most point for each column
        for (let x = 0; x < width; x++) {
            let bottomY = -1;
            for (let y = height - 1; y >= 0; y--) {
                const idx = (y * width + x) * 4;
                if (mask.data[idx] > 0) {
                    bottomY = y;
                    break;
                }
            }

            if (bottomY >= 0) {
                // Create gradient from bottom upward
                for (let y = 0; y < height; y++) {
                    const idx = (y * width + x) * 4;
                    if (mask.data[idx] > 0) {
                        const distance = bottomY - y;
                        const gradientValue = Math.exp(-distance / 50) * 255;
                        gradient.data[idx] = gradientValue;
                        gradient.data[idx + 1] = gradientValue;
                        gradient.data[idx + 2] = gradientValue;
                        gradient.data[idx + 3] = 255;
                    }
                }
            }
        }

        return gradient;
    }

    /**
     * Apply progressive blur (more blur farther from contact)
     */
    private applyProgressiveBlur(
        shadow: ImageData,
        mask: ImageData,
        offsetY: number,
        maxBlur: number
    ): ImageData {
        const width = shadow.width;
        const height = shadow.height;

        // Find bottom of subject
        let bottomY = 0;
        for (let y = height - 1; y >= 0; y--) {
            for (let x = 0; x < width; x++) {
                const idx = (y * width + x) * 4;
                if (mask.data[idx] > 0) {
                    bottomY = y;
                    break;
                }
            }
            if (bottomY > 0) break;
        }

        // Create multiple blur layers
        const tempCanvas = document.createElement('canvas');
        tempCanvas.width = width;
        tempCanvas.height = height;
        const tempCtx = tempCanvas.getContext('2d', { willReadFrequently: true })!;
        tempCtx.putImageData(shadow, 0, 0);

        const result = tempCtx.createImageData(width, height);
        result.data.set(shadow.data);

        // Apply varying blur levels
        const blurLevels = 5;
        for (let level = 0; level < blurLevels; level++) {
            const blurAmount = Math.round((maxBlur / blurLevels) * (level + 1));
            
            // Apply blur using canvas filter
            tempCtx.putImageData(shadow, 0, 0);
            tempCtx.filter = `blur(${blurAmount}px)`;
            tempCtx.drawImage(tempCanvas, 0, 0);
            tempCtx.filter = 'none';
            
            const blurred = tempCtx.getImageData(0, 0, width, height);

            // Blend based on distance from bottom
            const threshold = level / blurLevels;
            for (let y = 0; y < height; y++) {
                const distance = Math.max(0, y - bottomY);
                const maxDistance = height - bottomY;
                const normalizedDistance = maxDistance > 0 ? distance / maxDistance : 0;

                if (normalizedDistance >= threshold) {
                    for (let x = 0; x < width; x++) {
                        const idx = (y * width + x) * 4;
                        const blend = level === blurLevels - 1 ? 1 : 
                            Math.min(1, (normalizedDistance - threshold) * blurLevels);
                        
                        result.data[idx] = result.data[idx] * (1 - blend) + blurred.data[idx] * blend;
                        result.data[idx + 1] = result.data[idx + 1] * (1 - blend) + blurred.data[idx + 1] * blend;
                        result.data[idx + 2] = result.data[idx + 2] * (1 - blend) + blurred.data[idx + 2] * blend;
                    }
                }
            }
        }

        return result;
    }

    /**
     * Apply distance falloff to shadow
     */
    private applyDistanceFalloff(
        shadow: ImageData,
        mask: ImageData,
        offsetY: number,
        height: number
    ): ImageData {
        const width = shadow.width;

        // Find bottom of subject
        let bottomY = 0;
        for (let y = height - 1; y >= 0; y--) {
            for (let x = 0; x < width; x++) {
                const idx = (y * width + x) * 4;
                if (mask.data[idx] > 0) {
                    bottomY = y;
                    break;
                }
            }
            if (bottomY > 0) break;
        }

        const result = new ImageData(width, height);

        for (let y = 0; y < height; y++) {
            const distance = Math.max(0, y - bottomY);
            const falloff = Math.exp(-distance / 100);

            for (let x = 0; x < width; x++) {
                const idx = (y * width + x) * 4;
                result.data[idx] = shadow.data[idx] * falloff;
                result.data[idx + 1] = shadow.data[idx + 1] * falloff;
                result.data[idx + 2] = shadow.data[idx + 2] * falloff;
                result.data[idx + 3] = 255;
            }
        }

        return result;
    }

    /**
     * Create final composite
     */
    private createComposite(
        shadow: ImageData,
        mask: ImageData,
        params: ShadowParams
    ): HTMLCanvasElement {
        const width = shadow.width;
        const height = shadow.height;

        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d', { willReadFrequently: true })!;

        // Get foreground and background data
        const fgCtx = this.foregroundCanvas.getContext('2d', { willReadFrequently: true })!;
        const fgData = fgCtx.getImageData(0, 0, width, height);
        
        const bgCtx = this.backgroundCanvas.getContext('2d', { willReadFrequently: true })!;
        const bgData = bgCtx.getImageData(0, 0, width, height);

        // Create result image data
        const result = ctx.createImageData(width, height);

        // Manual pixel-by-pixel compositing to prevent shadow bleeding into foreground
        for (let i = 0; i < result.data.length; i += 4) {
            const shadowValue = shadow.data[i] / 255 * params.shadowIntensity;
            const fgAlpha = fgData.data[i + 3] / 255; // Foreground alpha from original image
            
            // CRITICAL: Shadow must ONLY affect background pixels where foreground is NOT present
            // Use foreground alpha (not mask) to block shadow completely where subject exists
            const shadowAmount = shadowValue * (1 - fgAlpha);
            
            // Apply shadow to background
            const bgR = bgData.data[i] * (1 - shadowAmount);
            const bgG = bgData.data[i + 1] * (1 - shadowAmount);
            const bgB = bgData.data[i + 2] * (1 - shadowAmount);
            
            // Proper alpha blending: foreground over shadowed background
            // This ensures foreground colors remain pure and unaffected
            result.data[i] = fgData.data[i] * fgAlpha + bgR * (1 - fgAlpha);
            result.data[i + 1] = fgData.data[i + 1] * fgAlpha + bgG * (1 - fgAlpha);
            result.data[i + 2] = fgData.data[i + 2] * fgAlpha + bgB * (1 - fgAlpha);
            result.data[i + 3] = 255;
        }

        ctx.putImageData(result, 0, 0);

        return canvas;
    }

    /**
     * Create shadow debug output
     */
    private createShadowDebug(shadow: ImageData): HTMLCanvasElement {
        const canvas = document.createElement('canvas');
        canvas.width = shadow.width;
        canvas.height = shadow.height;
        const ctx = canvas.getContext('2d')!;
        ctx.putImageData(shadow, 0, 0);
        return canvas;
    }

    /**
     * Create mask debug output
     */
    private createMaskDebug(mask: ImageData): HTMLCanvasElement {
        const canvas = document.createElement('canvas');
        canvas.width = mask.width;
        canvas.height = mask.height;
        const ctx = canvas.getContext('2d')!;
        ctx.putImageData(mask, 0, 0);
        return canvas;
    }
}
