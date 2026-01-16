#!/bin/bash
# Quick test script for Python implementation

echo "🎨 Testing Realistic Shadow Generator..."
echo ""

# Navigate to project directory
cd "$(dirname "$0")"

# Check if images exist
if [ ! -f "sample-images/25_1107O_11974 PB + 1 - Photo Calendar B_Lamborghini HAS.JPG" ]; then
    echo "❌ Sample images not found. Please ensure sample-images/ directory exists."
    exit 1
fi

echo "✅ Found sample images"
echo ""

# Run Python generator
echo "🐍 Running Python shadow generator..."
python3 python/shadow_generator.py \
    "sample-images/25_1107O_11974 PB + 1 - Photo Calendar B_Lamborghini HAS.JPG" \
    "sample-images/B_Child Room.JPG" \
    --angle 135 \
    --elevation 45 \
    --intensity 0.7 \
    --output-dir output

echo ""
echo "✅ Test complete!"
echo ""
echo "📁 Check output/ directory for:"
echo "   - composite.png (final result)"
echo "   - shadow_only.png (debug)"
echo "   - mask_debug.png (debug)"
