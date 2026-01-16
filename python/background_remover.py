"""
Background Removal Utility
Uses transparent-background for ML-based background removal.
Falls back to GrabCut for offline use.
"""

import cv2
import numpy as np
from typing import Tuple

# Try to import transparent-background
try:
    from transparent_background import Remover
    from PIL import Image
    TRBG_AVAILABLE = True
    print("transparent-background library loaded successfully")
except (ImportError, Exception) as e:
    TRBG_AVAILABLE = False
    print(f"Note: transparent-background not available ({type(e).__name__}). Using GrabCut fallback for background removal.")


def remove_background(image_path: str, use_rembg: bool = True) -> Tuple[np.ndarray, np.ndarray]:
    """
    Remove background from an image.
    
    Args:
        image_path: Path to input image
        use_rembg: Whether to use ML-based removal (if available)
        
    Returns:
        Tuple of (image_rgb, alpha_mask)
    """
    if use_rembg and TRBG_AVAILABLE:
        return _remove_with_ml(image_path)
    else:
        return _remove_with_grabcut(image_path)


def _remove_with_ml(image_path: str) -> Tuple[np.ndarray, np.ndarray]:
    """
    Remove background using transparent-background library.
    
    Args:
        image_path: Path to input image
        
    Returns:
        Tuple of (image_rgb, alpha_mask)
    """
    # Load image
    img = Image.open(image_path).convert('RGB')
    
    # Initialize remover
    remover = Remover()  # default (u2net)
    
    # Remove background - returns PIL Image with alpha channel
    output = remover.process(img)
    
    # Convert to numpy array
    image_array = np.array(output)
    
    # Extract RGB and alpha
    if image_array.shape[2] == 4:
        rgb = image_array[:, :, :3]
        alpha = image_array[:, :, 3]
    else:
        rgb = image_array
        alpha = np.ones(image_array.shape[:2], dtype=np.uint8) * 255
    
    # Convert RGB to BGR for OpenCV
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    
    return bgr, alpha


def _remove_with_grabcut(image_path: str) -> Tuple[np.ndarray, np.ndarray]:
    """
    Remove background using GrabCut algorithm.
    
    Args:
        image_path: Path to input image
        
    Returns:
        Tuple of (image_bgr, alpha_mask)
    """
    # Load image
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"Could not load image: {image_path}")
    
    height, width = image.shape[:2]
    
    # Initialize mask for GrabCut
    mask = np.zeros(image.shape[:2], np.uint8)
    
    # Create models for GrabCut
    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    
    # Define rectangle around subject (assume center focus)
    margin_x = int(width * 0.05)
    margin_y = int(height * 0.05)
    rect = (margin_x, margin_y, width - 2*margin_x, height - 2*margin_y)
    
    try:
        # Apply GrabCut algorithm
        cv2.grabCut(image, mask, rect, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_RECT)
        
        # Extract foreground
        mask2 = np.where((mask == 2) | (mask == 0), 0, 1).astype('uint8')
        alpha = mask2 * 255
        
        # Refine edges
        alpha = _refine_mask(alpha, image)
        
    except Exception as e:
        print(f"Warning: GrabCut failed ({e}), using simple thresholding")
        # Fallback to simple method
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        _, alpha = cv2.threshold(gray, 10, 255, cv2.THRESH_BINARY)
        
        # Clean up
        kernel = np.ones((5, 5), np.uint8)
        alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel)
        alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, kernel)
        alpha = cv2.GaussianBlur(alpha, (5, 5), 0)
    
    return image, alpha


def _refine_mask(mask: np.ndarray, image: np.ndarray) -> np.ndarray:
    """
    Refine mask edges for better compositing.
    
    Args:
        mask: Input mask (0-255)
        image: RGB image for edge-aware processing
        
    Returns:
        Refined mask
    """
    # Find edge regions
    edges = cv2.Canny(mask, 50, 150)
    kernel = np.ones((5, 5), np.uint8)
    edge_region = cv2.dilate(edges, kernel, iterations=2)
    
    # Apply edge-preserving smoothing
    mask_smooth = cv2.bilateralFilter(mask, d=9, sigmaColor=75, sigmaSpace=75)
    
    # Blend smoothed mask at edges
    result = mask.copy()
    edge_mask = edge_region > 0
    result[edge_mask] = mask_smooth[edge_mask]
    
    # Slight feathering
    result = cv2.GaussianBlur(result, (3, 3), 0)
    
    # Morphological cleanup
    kernel_small = np.ones((3, 3), np.uint8)
    result = cv2.morphologyEx(result, cv2.MORPH_CLOSE, kernel_small)
    result = cv2.morphologyEx(result, cv2.MORPH_OPEN, kernel_small)
    
    return result


def save_with_alpha(image_bgr: np.ndarray, alpha: np.ndarray, output_path: str):
    """
    Save image with alpha channel.
    
    Args:
        image_bgr: BGR image
        alpha: Alpha mask (0-255)
        output_path: Output file path
    """
    # Combine BGR and alpha
    bgra = np.dstack([image_bgr, alpha])
    cv2.imwrite(output_path, bgra)


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Remove background from image')
    parser.add_argument('input', help='Input image path')
    parser.add_argument('--output', default='output_nobg.png', help='Output path')
    parser.add_argument('--no-rembg', action='store_true', help='Disable rembg even if available')
    
    args = parser.parse_args()
    
    print(f"🖼️  Removing background from: {args.input}")
    print(f"📦 Using: {'rembg' if (not args.no_rembg and REMBG_AVAILABLE) else 'GrabCut'}")
    
    image, alpha = remove_background(args.input, use_rembg=not args.no_rembg)
    save_with_alpha(image, alpha, args.output)
    
    print(f"✅ Saved to: {args.output}")
