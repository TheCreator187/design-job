"""
Realistic Shadow Generator - Python Implementation
Generates realistic shadows with directional light, contact shadows, and soft falloff.
"""

import cv2
import numpy as np
from typing import Tuple, Optional
import argparse
from pathlib import Path

try:
    from background_remover import remove_background, REMBG_AVAILABLE
except ImportError:
    REMBG_AVAILABLE = False
    print("Warning: background_remover module not found")


class ShadowGenerator:
    def __init__(
        self,
        foreground_path: str,
        background_path: str,
        depth_map_path: Optional[str] = None,
        auto_remove_bg: bool = False
    ):
        """
        Initialize the shadow generator.
        
        Args:
            foreground_path: Path to foreground image with alpha channel
            background_path: Path to background image
            depth_map_path: Optional path to depth map (grayscale 0-255)
            auto_remove_bg: Automatically remove background using rembg/GrabCut
        """
        # Auto background removal if requested
        if auto_remove_bg:
            try:
                from background_remover import remove_background
                print("🔍 Removing background from foreground...")
                foreground_bgr, alpha = remove_background(foreground_path)
                # Combine into BGRA
                self.foreground = np.dstack([foreground_bgr, alpha])
                self.alpha = alpha
                self.foreground_rgb = foreground_bgr
            except Exception as e:
                print(f"Warning: Auto background removal failed: {e}")
                print("Falling back to manual loading...")
                auto_remove_bg = False
        
        if not auto_remove_bg:
            # Load foreground with alpha channel
            self.foreground = cv2.imread(foreground_path, cv2.IMREAD_UNCHANGED)
            if self.foreground is None:
                raise ValueError(f"Could not load foreground image: {foreground_path}")
        
            # Extract or create alpha channel
            if self.foreground.shape[2] == 4:
                self.alpha = self.foreground[:, :, 3]
                self.foreground_rgb = self.foreground[:, :, :3]
                # Refine alpha edges for better compositing
                self.alpha = self._refine_mask_edges(self.alpha, self.foreground_rgb)
        
        # Load background
        self.background = cv2.imread(background_path)
        if self.background is None:
            raise ValueError(f"Could not load background image: {background_path}")
        
        # Load depth map if provided
        self.depth_map = None
        if depth_map_path:
            self.depth_map = cv2.imread(depth_map_path, cv2.IMREAD_GRAYSCALE)
            if self.depth_map is None:
                print(f"Warning: Could not load depth map: {depth_map_path}")    else:
                # If no alpha, create mask using background removal
                self.foreground_rgb = self.foreground
                self.alpha = self._create_mask(self.foreground)
                # Refine extracted mask
                self.alpha = self._refine_mask_edges(self.alpha, self.foreground_rgb)
        
        # Resize background to match foreground if needed
        if self.background.shape[:2] != self.foreground_rgb.shape[:2]:
            self.background = cv2.resize(
                self.background,
                (self.foreground_rgb.shape[1], self.foreground_rgb.shape[0])
            )
    
    def _create_mask(self, image: np.ndarray) -> np.ndarray:
        """
        Create a mask from image using advanced background removal techniques.
        Uses GrabCut algorithm for intelligent foreground extraction.
        
        Args:
            image: Input image (BGR)
            
        Returns:
            Alpha mask (0-255)
        """
        height, width = image.shape[:2]
        
        # Initialize mask for GrabCut
        mask = np.zeros(image.shape[:2], np.uint8)
        
        # Create models for GrabCut
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        
        # Define rectangle around subject (assume center focus)
        # Leave margin for background
        margin_x = int(width * 0.1)
        margin_y = int(height * 0.1)
        rect = (margin_x, margin_y, width - 2*margin_x, height - 2*margin_y)
        
        # Apply GrabCut algorithm
        try:
            cv2.grabCut(image, mask, rect, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_RECT)
            
            # Extract foreground
            mask2 = np.where((mask == 2) | (mask == 0), 0, 1).astype('uint8')
            
            # Refine edges using bilateral filter for better edge preservation
            mask2_255 = mask2 * 255
            
            # Edge refinement - find edges and feather them
            edges = cv2.Canny(mask2_255, 50, 150)
            kernel = np.ones((3, 3), np.uint8)
            edges_dilated = cv2.dilate(edges, kernel, iterations=2)
            
            # Create feathered mask
            mask_refined = mask2_255.copy()
            
            # Apply distance transform for smooth falloff at edges
            dist_transform = cv2.distanceTransform(mask2_255, cv2.DIST_L2, 5)
            dist_transform = cv2.normalize(dist_transform, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
            
            # Blend distance transform at edges for soft falloff
            edge_region = edges_dilated > 0
            mask_refined[edge_region] = dist_transform[edge_region]
            
            # Final smoothing with bilateral filter to preserve edges
            mask_refined = cv2.bilateralFilter(mask_refined, 9, 75, 75)
            
            # Morphological operations for cleanup
            kernel_small = np.ones((3, 3), np.uint8)
            mask_refined = cv2.morphologyEx(mask_refined, cv2.MORPH_CLOSE, kernel_small)
            mask_refined = cv2.morphologyEx(mask_refined, cv2.MORPH_OPEN, kernel_small)
            
            return mask_refined
            
        except Exception as e:
            print(f"Warning: GrabCut failed ({e}), using fallback method")
            # Fallback to simple thresholding
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            _, mask_simple = cv2.threshold(gray, 10, 255, cv2.THRESH_BINARY)
            
            # Clean up with morphological operations
            kernel = np.ones((5, 5), np.uint8)
            mask_simple = cv2.morphologyEx(mask_simple, cv2.MORPH_CLOSE, kernel)
            mask_simple = cv2.morphologyEx(mask_simple, cv2.MORPH_OPEN, kernel)
            mask_simple = cv2.GaussianBlur(mask_simple, (5, 5), 0)
            
            return mask_simple
    
    def _refine_mask_edges(self, mask: np.ndarray, image: np.ndarray) -> np.ndarray:
        """
        Refine mask edges for better compositing, especially for hair and fine details.
        
        Args:
            mask: Input mask (0-255)
            image: RGB image for edge-aware processing
            
        Returns:
            Refined mask
        """
        # Find edge regions
        edges = cv2.Canny(mask, 50, 150)
        kernel = np.ones((5, 5), np.uint8)
        edge_region = cv2.dilate(edges, kernel, iterations=3)
        
        # Apply edge-preserving smoothing
        mask_float = mask.astype(np.float32) / 255.0
        
        # Use bilateral filter for edge-aware smoothing
        mask_smooth = cv2.bilateralFilter(
            (mask_float * 255).astype(np.uint8), 
            d=9, 
            sigmaColor=75, 
            sigmaSpace=75
        )
        
        # Blend smoothed mask only at edges
        result = mask.copy()
        edge_mask = edge_region > 0
        result[edge_mask] = mask_smooth[edge_mask]
        
        # Apply slight feathering to avoid hard edges
        result = cv2.GaussianBlur(result, (3, 3), 0)
        
        return result
    
    def generate_shadow(
        self,
        light_angle: float = 45.0,
        light_elevation: float = 45.0,
        shadow_intensity: float = 0.7,
        contact_darkness: float = 0.9,
        max_blur: int = 50
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Generate realistic shadow based on light parameters.
        
        Args:
            light_angle: Light direction in degrees (0-360)
            light_elevation: Light elevation in degrees (0-90)
            shadow_intensity: Overall shadow darkness (0-1)
            contact_darkness: Darkness at contact point (0-1)
            max_blur: Maximum blur kernel size
            
        Returns:
            Tuple of (composite, shadow_only, mask_debug)
        """
        height, width = self.alpha.shape
        
        # Convert angles to radians
        angle_rad = np.radians(light_angle)
        elevation_rad = np.radians(light_elevation)
        
        # Calculate shadow offset based on light direction
        # Lower elevation = longer shadow
        shadow_length = int(100 * (1 - elevation_rad / (np.pi / 2)))
        offset_x = int(shadow_length * np.cos(angle_rad))
        offset_y = int(shadow_length * np.sin(angle_rad))
        
        # Create base shadow from alpha mask
        shadow_mask = self.alpha.copy().astype(np.float32) / 255.0
        
        # Apply contact shadow - darker near bottom of subject
        contact_gradient = self._create_contact_gradient(shadow_mask)
        shadow_mask = shadow_mask * (1 - contact_gradient * contact_darkness)
        
        # Create shadow layer with offset
        shadow_layer = np.zeros((height, width), dtype=np.float32)
        
        # Calculate bounds for shadow placement
        src_y_start = max(0, -offset_y)
        src_y_end = min(height, height - offset_y)
        src_x_start = max(0, -offset_x)
        src_x_end = min(width, width - offset_x)
        
        dst_y_start = max(0, offset_y)
        dst_y_end = min(height, height + offset_y)
        dst_x_start = max(0, offset_x)
        dst_x_end = min(width, width + offset_x)
        
        # Place shadow with offset
        shadow_layer[
            dst_y_start:dst_y_end,
            dst_x_start:dst_x_end
        ] = shadow_mask[
            src_y_start:src_y_end,
            src_x_start:src_x_end
        ]
        
        # Apply progressive blur - more blur farther from contact
        blurred_shadow = self._apply_progressive_blur(
            shadow_layer,
            shadow_mask,
            offset_x,
            offset_y,
            max_blur
        )
        
        # Apply depth map warping if available
        if self.depth_map is not None:
            blurred_shadow = self._apply_depth_warp(blurred_shadow)
        
        # Apply falloff - shadow fades with distance
        falloff_shadow = self._apply_distance_falloff(
            blurred_shadow,
            shadow_mask,
            offset_x,
            offset_y
        )
        
        # Scale by shadow intensity
        final_shadow = falloff_shadow * shadow_intensity
        
        # Create composite
        composite = self._create_composite(final_shadow)
        
        # Create debug outputs
        shadow_only = (final_shadow * 255).astype(np.uint8)
        shadow_only = cv2.cvtColor(shadow_only, cv2.COLOR_GRAY2BGR)
        
        mask_debug = cv2.cvtColor(self.alpha, cv2.COLOR_GRAY2BGR)
        
        return composite, shadow_only, mask_debug
    
    def _create_contact_gradient(self, mask: np.ndarray) -> np.ndarray:
        """
        Create gradient that's strongest at bottom of subject (contact area).
        
        Args:
            mask: Subject mask
            
        Returns:
            Gradient mask (0-1)
        """
        height, width = mask.shape
        
        # Find bottom-most point of subject for each column
        gradient = np.zeros_like(mask)
        
        for x in range(width):
            column = mask[:, x]
            nonzero = np.nonzero(column)[0]
            if len(nonzero) > 0:
                bottom_y = nonzero[-1]
                # Create gradient from bottom upward
                for y in range(height):
                    if mask[y, x] > 0:
                        distance = bottom_y - y
                        # Exponential falloff
                        gradient[y, x] = np.exp(-distance / 50.0)
        
        return gradient
    
    def _apply_progressive_blur(
        self,
        shadow: np.ndarray,
        original_mask: np.ndarray,
        offset_x: int,
        offset_y: int,
        max_blur: int
    ) -> np.ndarray:
        """
        Apply blur that increases with distance from contact point.
        
        Args:
            shadow: Shadow layer
            original_mask: Original subject mask
            offset_x: Horizontal shadow offset
            offset_y: Vertical shadow offset
            max_blur: Maximum blur kernel size
            
        Returns:
            Blurred shadow
        """
        height, width = shadow.shape
        
        # Calculate distance from each pixel to nearest contact point
        # For simplicity, use distance from bottom of subject
        y_coords, x_coords = np.mgrid[0:height, 0:width]
        
        # Find bottom of subject
        mask_coords = np.column_stack(np.where(original_mask > 0))
        if len(mask_coords) == 0:
            return shadow
        
        bottom_y = mask_coords[:, 0].max()
        
        # Distance from bottom
        distance = np.maximum(0, y_coords - bottom_y)
        
        # Normalize distance (0-1)
        max_distance = height - bottom_y if bottom_y < height else 1
        if max_distance > 0:
            normalized_distance = np.clip(distance / max_distance, 0, 1)
        else:
            normalized_distance = np.zeros_like(distance, dtype=np.float32)
        
        # Apply varying blur
        result = shadow.copy()
        
        # Use multiple blur levels for smooth transition
        blur_levels = 5
        for i in range(blur_levels):
            threshold = i / blur_levels
            blur_size = int(3 + (max_blur - 3) * (i / blur_levels))
            if blur_size % 2 == 0:
                blur_size += 1  # Must be odd
            
            blurred = cv2.GaussianBlur(shadow, (blur_size, blur_size), 0)
            
            # Blend based on distance
            mask = (normalized_distance >= threshold).astype(np.float32)
            if i < blur_levels - 1:
                next_threshold = (i + 1) / blur_levels
                mask = mask * (1 - np.clip(
                    (normalized_distance - threshold) / (next_threshold - threshold),
                    0,
                    1
                ))
            
            result = result * (1 - mask) + blurred * mask
        
        return result
    
    def _apply_depth_warp(self, shadow: np.ndarray) -> np.ndarray:
        """
        Warp shadow based on depth map for realistic surface interaction.
        
        Args:
            shadow: Shadow layer
            
        Returns:
            Warped shadow
        """
        if self.depth_map is None:
            return shadow
        
        # Resize depth map to match shadow
        depth = cv2.resize(self.depth_map, (shadow.shape[1], shadow.shape[0]))
        depth = depth.astype(np.float32) / 255.0
        
        # Create displacement map from depth
        # Higher depth = more displacement
        displacement_scale = 20
        
        height, width = shadow.shape
        y_coords, x_coords = np.mgrid[0:height, 0:width].astype(np.float32)
        
        # Displace based on depth
        x_coords_warped = x_coords + depth * displacement_scale
        y_coords_warped = y_coords
        
        # Remap shadow
        warped = cv2.remap(
            shadow,
            x_coords_warped,
            y_coords_warped,
            cv2.INTER_LINEAR
        )
        
        return warped
    
    def _apply_distance_falloff(
        self,
        shadow: np.ndarray,
        original_mask: np.ndarray,
        offset_x: int,
        offset_y: int
    ) -> np.ndarray:
        """
        Apply opacity falloff based on distance from subject.
        
        Args:
            shadow: Shadow layer
            original_mask: Original subject mask
            offset_x: Horizontal shadow offset
            offset_y: Vertical shadow offset
            
        Returns:
            Shadow with falloff applied
        """
        height, width = shadow.shape
        
        # Find subject bounds
        mask_coords = np.column_stack(np.where(original_mask > 0))
        if len(mask_coords) == 0:
            return shadow
        
        bottom_y = mask_coords[:, 0].max()
        
        # Create distance map from bottom of subject
        y_coords, x_coords = np.mgrid[0:height, 0:width]
        distance = np.maximum(0, y_coords - bottom_y)
        
        # Exponential falloff
        falloff = np.exp(-distance / 100.0)
        
        return shadow * falloff
    
    def _create_composite(self, shadow: np.ndarray) -> np.ndarray:
        """
        Composite foreground and shadow onto background.
        
        Args:
            shadow: Final shadow layer (0-1)
            
        Returns:
            Composite image
        """
        # Create alpha channels
        alpha_normalized = self.alpha.astype(np.float32) / 255.0
        alpha_3ch = np.stack([alpha_normalized] * 3, axis=-1)
        inverse_alpha_3ch = 1.0 - alpha_3ch
        
        # Start with background
        background_float = self.background.copy().astype(np.float32)
        foreground_float = self.foreground_rgb.astype(np.float32)
        
        # CRITICAL FIX: Apply shadow ONLY to background areas (where foreground is NOT present)
        # This prevents shadow from darkening the foreground/subject
        shadow_3ch = np.stack([shadow] * 3, axis=-1)
        
        # Shadow mask - only apply shadow where there's NO foreground
        shadow_masked = shadow_3ch * inverse_alpha_3ch
        
        # Apply shadow to background
        background_with_shadow = background_float * (1 - shadow_masked)
        
        # Composite foreground over shadowed background using proper alpha blending
        # This keeps the foreground colors pure and unaffected by shadow
        result = foreground_float * alpha_3ch + background_with_shadow * inverse_alpha_3ch
        
        return result.astype(np.uint8)


def main():
    parser = argparse.ArgumentParser(description='Generate realistic shadows')
    parser.add_argument('foreground', help='Foreground image path')
    parser.add_argument('background', help='Background image path')
    parser.add_argument('--depth-map', help='Optional depth map path')
    parser.add_argument('--angle', type=float, default=45.0, help='Light angle (0-360)')
    parser.add_argument('--elevation', type=float, default=45.0, help='Light elevation (0-90)')
    parser.add_argument('--intensity', type=float, default=0.7, help='Shadow intensity (0-1)')
    parser.add_argument('--output-dir', default='output', help='Output directory')
    parser.add_argument('--auto-remove-bg', action='store_true', 
                       help='Automatically remove background from foreground')
    
    args = parser.parse_args()
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)
    
    print("🎨 Realistic Shadow Generator - Python")
    print(f"📁 Foreground: {args.foreground}")
    print(f"📁 Background: {args.background}")
    if args.auto_remove_bg:
        print("🔍 Auto background removal: Enabled")
    print(f"☀️  Light Angle: {args.angle}°")
    print(f"📐 Light Elevation: {args.elevation}°")
    
    # Generate shadow
    generator = ShadowGenerator(
        args.foreground, 
        args.background, 
        args.depth_map,
        auto_remove_bg=args.auto_remove_bg
    tion (0-90)')
    parser.add_argument('--intensity', type=float, default=0.7, help='Shadow intensity (0-1)')
    parser.add_argument('--output-dir', default='output', help='Output directory')
    
    args = parser.parse_args()
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)
    
    print("🎨 Realistic Shadow Generator - Python")
    print(f"📁 Foreground: {args.foreground}")
    print(f"📁 Background: {args.background}")
    print(f"☀️ Light Angle: {args.angle}°")
    print(f"📐 Light Elevation: {args.elevation}°")
    
    # Generate shadow
    generator = ShadowGenerator(args.foreground, args.background, args.depth_map)
    composite, shadow_only, mask_debug = generator.generate_shadow(
        light_angle=args.angle,
        light_elevation=args.elevation,
        shadow_intensity=args.intensity
    )
    
    # Save outputs
    cv2.imwrite(str(output_dir / 'composite.png'), composite)
    cv2.imwrite(str(output_dir / 'shadow_only.png'), shadow_only)
    cv2.imwrite(str(output_dir / 'mask_debug.png'), mask_debug)
    
    print(f"\n✅ Generated outputs in {output_dir}/")
    print("   - composite.png")
    print("   - shadow_only.png")
    print("   - mask_debug.png")


if __name__ == '__main__':
    main()
