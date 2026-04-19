from PIL import Image, ImageDraw, ImageFont
import os

# Create icons directory
os.makedirs('store/static', exist_ok=True)

# Icon sizes
sizes = [72, 96, 128, 144, 152, 192, 384, 512]

print("Creating app icons...")

for size in sizes:
    # Create image
    img = Image.new('RGB', (size, size), color='#667eea')
    draw = ImageDraw.Draw(img)
    
    # Draw text
    text = "E"
    try:
        # Try to use a system font
        font = ImageFont.truetype("arial.ttf", size//2)
    except:
        # Fallback to default font
        font = ImageFont.load_default()
    
    # Get text size and position
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    position = ((size - text_width) // 2, (size - text_height) // 2)
    
    # Draw text
    draw.text(position, text, fill='white', font=font)
    
    # Save image
    img.save(f'store/static/icon-{size}x{size}.png')
    print(f"✅ Created icon-{size}x{size}.png")

print("\n🎉 All icons created successfully!")
print(f"Location: C:\\Users\\Majok Chol\\Desktop\\ecommerce_site\\store\\static\\")