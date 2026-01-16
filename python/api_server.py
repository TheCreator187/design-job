"""
Simple Flask API server for background removal
"""

from flask import Flask, request, send_file
from flask_cors import CORS
import io
import sys
import cv2
from background_remover import remove_background
from PIL import Image
import numpy as np

app = Flask(__name__)
CORS(app)  # Enable CORS for web app

@app.route('/remove-background', methods=['POST'])
def remove_bg_endpoint():
    """
    Remove background from uploaded image
    """
    try:
        print("Received background removal request")
        
        # Get image from request
        if 'image' not in request.files:
            print("Error: No image provided")
            return {'error': 'No image provided'}, 400
        
        image_file = request.files['image']
        use_rembg = request.form.get('use_rembg', 'true').lower() == 'true'
        
        print(f"Processing image, use_rembg={use_rembg}")
        
        # Save temporarily
        temp_path = '/tmp/temp_input.png'
        image_file.save(temp_path)
        print(f"Saved to {temp_path}")
        
        # Process with background remover
        print("Calling background remover...")
        image_bgr, alpha_mask = remove_background(temp_path, use_rembg=use_rembg)
        print(f"Background removed. Image shape: {image_bgr.shape}, Mask shape: {alpha_mask.shape}")
        
        # Convert BGR to RGB for PIL (remove_background returns BGR for OpenCV)
        image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        
        # Create RGBA image
        height, width = image_rgb.shape[:2]
        rgba = np.zeros((height, width, 4), dtype=np.uint8)
        rgba[:, :, :3] = image_rgb
        rgba[:, :, 3] = alpha_mask
        
        print("Creating PIL Image...")
        # Convert to PIL Image
        result_image = Image.fromarray(rgba, 'RGBA')
        
        # Save to bytes
        img_io = io.BytesIO()
        result_image.save(img_io, 'PNG')
        img_io.seek(0)
        
        print(f"Sending response, size: {img_io.getbuffer().nbytes} bytes")
        
        return send_file(
            img_io, 
            mimetype='image/png',
            as_attachment=False,
            download_name='result.png'
        )
        
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return {'error': str(e)}, 500

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return {'status': 'ok'}

if __name__ == '__main__':
    print("Starting background removal API server on http://localhost:8000")
    print("Make sure opencv-python and other dependencies are installed!")
    app.run(host='0.0.0.0', port=8000, debug=True)
