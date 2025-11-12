import streamlit as st
import os
import io
import tempfile
import base64
import zipfile
from PIL import Image
from google import genai
from google.genai import types
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Nano Banana - Experiência Gourmet",
    page_icon="🍽️",
    layout="wide"
)

# Custom CSS for restaurant event theme
st.markdown("""
<style>
    .main-header {
        text-align: center;
        color: #B85C38;
        margin-bottom: 2rem;
        font-family: 'Georgia', serif;
    }
    .party-section {
        background: linear-gradient(135deg, #2C3E50 0%, #4C3738 100%);
        color: #F8F4EC;
        padding: 1.5rem;
        border-radius: 15px;
        margin: 1rem 0;
        box-shadow: 0 8px 32px rgba(0,0,0,0.15);
    }
    .upload-section {
        background-color: #FAF5EF;
        padding: 2rem;
        border-radius: 15px;
        margin: 1rem 0;
        border: 2px dashed #B85C38;
        text-align: center;
    }
    .prompt-section {
        padding: 1rem;
        margin: 1rem 0;
    }
    .results-section {
        background-color: #E8F6F0;
        padding: 1.5rem;
        border-radius: 10px;
        margin: 1rem 0;
        border-left: 4px solid #3C8D70;
    }
    .stButton > button {
        background: linear-gradient(45deg, #B85C38, #F0A500);
        color: white;
        border: none;
        border-radius: 25px;
        padding: 0.5rem 2rem;
        font-weight: bold;
        transition: all 0.3s ease;
    }
    .stButton > button:hover {
        transform: scale(1.05);
        box-shadow: 0 5px 15px rgba(0,0,0,0.2);
    }
    
    /* Mobile optimizations */
    @media (max-width: 768px) {
        .main-container {
            padding: 0.5rem;
        }
        .party-section {
            margin: 0.5rem 0;
            padding: 1rem;
        }
        .upload-section {
            padding: 1rem;
        }
        .prompt-section {
            padding: 1rem;
        }
        
        /* Mobile photo display optimizations */
        .stImage > img {
            border-radius: 10px;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
        }
        
        /* Camera input styling */
        .stCameraInput > div {
            border-radius: 10px;
            overflow: hidden;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
        }
        
        /* Button improvements for mobile */
        .stButton > button {
            font-size: 14px;
            padding: 0.75rem 1.5rem;
            min-height: 44px; /* iOS touch target minimum */
        }
        
        /* Tabs styling for mobile */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
        }
        
        .stTabs [data-baseweb="tab"] {
            border-radius: 8px;
            padding: 8px 16px;
            font-weight: bold;
        }
        
        .stTabs [aria-selected="true"] {
            background-color: #B85C38;
            color: white;
        }
        
        /* Column spacing for mobile */
        .stColumn {
            margin-bottom: 1rem;
        }
        
        /* Success/error message styling */
        .stAlert {
            border-radius: 8px;
            font-size: 14px;
        }
    }
    
    /* Touch-friendly improvements */
    @media (pointer: coarse) {
        .stButton > button {
            min-height: 44px;
            min-width: 44px;
        }
        
        .stCheckbox > label {
            min-height: 44px;
            display: flex;
            align-items: center;
        }
    }
</style>
""", unsafe_allow_html=True)

# Pre-defined prompt for the restaurant event
PREDEFINED_PROMPTS = {
    "gordom_hug": (
        "👨‍🍳 Abraço do Gordom Ramsay - Criar um ambiente elegante de restaurante e mostrar o chef "
        "fictício 'Gordom Ramsay', inspirado num chef britânico famoso, a abraçar o participante com "
        "expressão calorosa e luxo gastronómico."
    ),
}

def process_image_for_high_quality(image):
    """Process image for maximum quality and API compatibility"""
    try:
        # Convert to RGB if necessary (important for JPEG output)
        if image.mode in ('RGBA', 'LA', 'P'):
            # Create a white background for transparent images
            background = Image.new('RGB', image.size, (255, 255, 255))
            if image.mode == 'P':
                image = image.convert('RGBA')
            background.paste(image, mask=image.split()[-1] if image.mode == 'RGBA' else None)
            image = background
        elif image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Keep original size for maximum quality, only resize if extremely large
        max_size = 4096  # Increased for higher quality
        if max(image.size) > max_size:
            ratio = max_size / max(image.size)
            new_size = (int(image.width * ratio), int(image.height * ratio))
            image = image.resize(new_size, Image.Resampling.LANCZOS)
        
        return image
    except Exception as e:
        st.error(f"❌ Erro ao processar a imagem: {str(e)}")
        return None

def generate_single_photo(uploaded_image, prompt_name, prompt_description):
    """Generate a single photo for a specific prompt"""
    try:
        client = genai.Client(
            api_key=os.environ.get("GEMINI_API_KEY"),
        )

        model = "gemini-2.5-flash-image-preview"
        
        # Create focused prompt for this specific theme with quality emphasis
        full_prompt = (
            "🍽️ Gourmet restaurant event photoshoot. Remove the green screen background and "
            f"{prompt_description} Deliver a high-resolution, elegant and welcoming photograph suitable "
            "for a premium culinary experience. Keep the participant in focus with flattering lighting, "
            "realistic textures and vibrant yet refined colours."
        )
        
        response = client.models.generate_content(
            model=model,
            contents=[full_prompt, uploaded_image],
        )

        generated_images = []
        
        # Check if response and candidates exist
        if not response or not response.candidates or len(response.candidates) == 0:
            st.error(f"❌ Sem resposta da IA para {prompt_name}")
            return []
        
        candidate = response.candidates[0]
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) if content else None
        if not parts:
            finish_reason = getattr(candidate, "finish_reason", None)
            safety_notes = []
            for rating in getattr(candidate, "safety_ratings", []) or []:
                category = getattr(rating, "category", None)
                if hasattr(category, "name"):
                    category = category.name
                elif category is not None:
                    category = str(category)
                if getattr(rating, "blocked", False):
                    safety_notes.append(category)
            prompt_feedback = getattr(response, "prompt_feedback", None)
            block_reason = getattr(prompt_feedback, "block_reason", None) if prompt_feedback else None
            if block_reason:
                safety_notes.append(str(block_reason))
            detalhes = ", ".join(filter(None, safety_notes)) or "motivo não fornecido"
            if finish_reason and str(finish_reason).lower() != "finish_reason_unspecified":
                detalhes += f" (finish_reason: {finish_reason})"
            st.error(f"❌ Conteúdo bloqueado ou indisponível para {prompt_name}. Detalhes: {detalhes}")
            return []
        
        for part in parts:
            if part.text is not None:
                st.info(f"💭 {prompt_name}: {part.text}")
            elif part.inline_data is not None:
                # Generate the image for session use only
                safe_name = prompt_name.replace(" ", "_").replace("📂", "").strip()
                file_name = f"evento_gastronomico_{safe_name}.jpg"
                image = Image.open(io.BytesIO(part.inline_data.data))
                
                # Process image for high quality
                image = process_image_for_high_quality(image)
                if image is None:
                    continue
                
                # Show success message
                st.success(f"✅ Imagem gerada: {prompt_name}")
                
                # Add to display list (kept in session memory only)
                generated_images.append((image, file_name, prompt_name))
        
        return generated_images
        
    except Exception as e:
        st.error(f"❌ Erro ao criar a foto {prompt_name}: {str(e)}")
        return []

def generate_party_photos(uploaded_image, selected_prompts, custom_prompts):
    """Generate multiple photos - one per prompt"""
    if not selected_prompts and not custom_prompts:
        return []
    
    generated_images = []
    total_photos = len(selected_prompts) + len(custom_prompts)
    
    # Create progress containers
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    current_index = 0
    
    # Generate photos for predefined prompts
    for prompt_key in selected_prompts:
        if prompt_key in PREDEFINED_PROMPTS:
            current_index += 1
            prompt_name = PREDEFINED_PROMPTS[prompt_key]
            status_text.text(f"A gerar • {prompt_name}")
            progress_bar.progress(current_index / total_photos)
            
            with st.spinner("A gerar imagem..."):
                photos = generate_single_photo(uploaded_image, prompt_name, PREDEFINED_PROMPTS[prompt_key])
                generated_images.extend(photos)
    
    # Generate photos for custom prompts
    for custom_prompt in custom_prompts:
        if custom_prompt.strip():
            current_index += 1
            prompt_name = "Criação Personalizada"
            status_text.text("A gerar • Prompt personalizado")
            progress_bar.progress(current_index / total_photos)
            
            with st.spinner("A gerar imagem personalizada..."):
                photos = generate_single_photo(uploaded_image, f"Personalizado: {custom_prompt}", custom_prompt)
                generated_images.extend(photos)
    
    # Complete progress
    progress_bar.progress(1.0)
    if generated_images:
        status_text.text("Pronto! Imagens geradas.")
    else:
        status_text.text("Nenhuma imagem disponível para download.")
    
    return generated_images

def main():
    # Header
    st.markdown('<h1 class="main-header">🍽️ Nano Banana — O Gerente</h1>', unsafe_allow_html=True)
    st.markdown('<div style="text-align: center; font-size: 18px; color: #444; margin-bottom: 2rem;">📱 Evento para restaurantes: transforma um fundo verde num abraço do Gordom Ramsay.</div>', unsafe_allow_html=True)
    
    # Initialize session state
    if 'generated_images' not in st.session_state:
        st.session_state.generated_images = []
    
    # Single column mobile-first layout
    st.markdown('### 📸 1. Fotografia base')
    st.caption("Carregue um ficheiro ou utilize a câmara com fundo verde.")
    
    # Create tabs for different input methods
    tab1, tab2 = st.tabs(["📁 Carregar ficheiro", "📱 Câmara"])
    
    current_image = None
    image_source = None
    
    with tab1:
        st.markdown("**📁 Carregamento de ficheiro**")
        st.caption("Use uma fotografia existente ou tire uma nova através do gestor de ficheiros.")
        
        uploaded_file = st.file_uploader(
            "Carregue da galeria ou tire uma fotografia",
            type=['png', 'jpg', 'jpeg', 'webp', 'heic'],
            help="Carregue uma fotografia da galeria ou tire uma nova. Utilize um fundo verde brilhante para melhores resultados!",
            key="photo_upload"
        )
        
        if uploaded_file is not None:
            try:
                raw_image = Image.open(uploaded_file)
                current_image = process_image_for_high_quality(raw_image)
                if current_image:
                    resolution = f"{current_image.width}x{current_image.height}"
                    image_source = "Carregamento de ficheiro"
                    st.success(f"✅ Fotografia carregada ({resolution} píxeis).")
                else:
                    st.error("❌ Não foi possível processar a fotografia carregada")
            except Exception as e:
                st.error(f"❌ Erro ao processar a fotografia carregada: {str(e)}")
                st.caption("Tente outra fotografia ou utilize a opção de câmara.")
    
    with tab2:
        st.markdown("**📱 Câmara**")
        st.caption("Capte uma fotografia diretamente no dispositivo.")
        
        camera_photo = st.camera_input(
            "Tire uma fotografia com fundo verde",
            help="Use a câmara para captar a fotografia com um fundo verde bem iluminado para resultados optimizados.",
            key="camera_input"
        )
        
        if camera_photo is not None:
            try:
                raw_image = Image.open(camera_photo)
                current_image = process_image_for_high_quality(raw_image)
                if current_image:
                    resolution = f"{current_image.width}x{current_image.height}"
                    image_source = "Câmara"
                    st.success(f"✅ Fotografia captada ({resolution} píxeis).")
                else:
                    st.error("❌ Não foi possível processar a fotografia da câmara")
            except Exception as e:
                st.error(f"❌ Erro ao processar a fotografia da câmara: {str(e)}")
                st.caption("Tente novamente garantindo um fundo verde uniforme.")
    
    # Display the image if successfully loaded
    if current_image is not None:
        try:
            # Resize image for mobile display while maintaining aspect ratio
            display_width = min(400, current_image.width)
            aspect_ratio = current_image.height / current_image.width
            display_height = int(display_width * aspect_ratio)
            
            st.image(
                current_image, 
                caption=f"🎭 Fotografia original com fundo verde ({image_source})", 
                width=display_width
            )
            
            # Store in session state
            st.session_state.current_image = current_image
            
            # Show detailed image info with quality assessment
            total_pixels = current_image.width * current_image.height
            st.caption(f"📊 {current_image.width}x{current_image.height} píxeis • {total_pixels:,} no total • modo {current_image.mode}")
            
            # Quality assessment
            if total_pixels >= 500000:  # 500k pixels or more
                st.success("🎯 Qualidade excelente para o abraço do chef.")
            elif total_pixels >= 100000:  # 100k pixels or more
                st.success("🎯 Boa qualidade: pronto para o cenário gastronómico.")
            else:
                st.warning("⚠️ Resolução baixa, mas ainda útil para um registo divertido.")
            
        except Exception as e:
            st.error(f"❌ Erro ao apresentar a imagem: {str(e)}")
            st.caption("A imagem pode estar corrompida ou num formato não suportado.")
    else:
        st.caption("👆 Tire uma fotografia ou carregue um ficheiro para continuar.")

    st.markdown('</div>', unsafe_allow_html=True)
    
    #st.markdown('<div class="party-section">', unsafe_allow_html=True)
    st.markdown('### 🎨 Passo 2: Escolha o estilo')
    st.markdown('Escolha o abraço do Gordom Ramsay ou escreva um prompt personalizado.')

    incluir_gordom = st.checkbox(PREDEFINED_PROMPTS["gordom_hug"], key="predefined_gordom", value=True)
    custom_prompt = st.text_area(
        "💡 Prompt personalizado (opcional)",
        placeholder="ex.: Criar uma cozinha profissional cheia de vapor e luz quente",
        key="custom_prompt_input"
    ).strip()

    selected_prompts = ["gordom_hug"] if incluir_gordom else []
    custom_prompts = [custom_prompt] if custom_prompt else []
    
    
    # Generate section
    if 'current_image' in st.session_state:
        st.markdown('### 🚀 3. Gerar a imagem')
        
        # Show selected prompts summary
        if selected_prompts or custom_prompts:
            st.caption("🎯 Seleção atual:")
            
            # Show predefined selections
            for prompt_key in selected_prompts:
                st.markdown(f"✅ {PREDEFINED_PROMPTS[prompt_key]}")
            
            # Show custom selections
            for prompt in custom_prompts:
                st.markdown(f"✅ {prompt}")
        
        if st.button("🎨 Gerar imagem", type="primary", disabled=not (selected_prompts or custom_prompts)):
            if not os.environ.get("GEMINI_API_KEY"):
                st.error("❌ Defina a variável GEMINI_API_KEY no ficheiro .env.")
            else:
                # Show estimated time
                total_prompts = len(selected_prompts) + len(custom_prompts)
                tempo_estimado = max(20, total_prompts * 18)
                rotulo_prompts = "imagem" if total_prompts == 1 else "imagens"
                st.caption(f"⏱️ Estimativa: {tempo_estimado} s para {total_prompts} {rotulo_prompts}.")
                
                # Generate the photos
                generated_images = generate_party_photos(
                    st.session_state.current_image,
                    selected_prompts,
                    custom_prompts
                )
                
                # Store generated images in session state
                st.session_state.generated_images = generated_images
                total_geradas = len(generated_images)
                etiqueta_total = "imagem" if total_geradas == 1 else "imagens"
                
                # Show completion message
                if total_geradas:
                    st.success(f"🎉 Gerámos {total_geradas} {etiqueta_total} dignas de chef!")
                else:
                    st.warning("⚠️ A IA não devolveu nenhuma imagem desta vez.")
        
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Results section
    if 'generated_images' in st.session_state and st.session_state.generated_images:
        st.markdown('<div class="results-section">', unsafe_allow_html=True)
        st.markdown('### 🎉 As suas imagens gastronómicas')
        
        # Vertical gallery for generated images
        total_images = len(st.session_state.generated_images)
        
        if total_images > 0:
            st.markdown(f"**📸 {total_images} imagem(ns) geradas:**")
            
            for i, image_data in enumerate(st.session_state.generated_images):
                # Handle different image data formats
                if len(image_data) == 3:
                    image, filename, prompt_name = image_data
                    caption = f"🎨 {prompt_name}"
                else:
                    image, filename = image_data
                    caption = f"🎨 Imagem {i + 1}"
                
                # Display image
                st.image(image, caption=caption, width=500)
                
                # Download button below each image
                download_label = f"📥 Descarregar: {prompt_name}" if len(image_data) == 3 else f"📥 Descarregar imagem {i + 1}"
                
                # Create download button with maximum quality
                buf = io.BytesIO()
                image.save(buf, format='JPEG', quality=100, optimize=False)
                byte_im = buf.getvalue()
                
                st.download_button(
                    label=download_label,
                    data=byte_im,
                    file_name=filename,
                    mime="image/jpeg",
                    key=f"gallery_download_{i}"
                )
                
                # Add some space between photos
                if i < total_images - 1:
                    st.markdown("---")
        
        # Download options
        st.markdown("**📥 Download:**")
        st.caption("As imagens só ficam guardadas nesta sessão — descarregue antes de sair.")
        
        # Create zip file with all photos
        if st.button("📦 Descarregar tudo em ZIP", type="primary", key="download_all"):
            try:
                # Create a zip file in memory
                zip_buffer = io.BytesIO()
                
                with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                    for i, image_data in enumerate(st.session_state.generated_images):
                        if len(image_data) == 3:
                            image, filename, prompt_name = image_data
                        else:
                            image, filename = image_data
                            prompt_name = f"Imagem_{i+1}"
                        
                        # Create high-quality image data
                        img_buffer = io.BytesIO()
                        image.save(img_buffer, format='JPEG', quality=100, optimize=False)
                        img_buffer.seek(0)
                        
                        # Add to zip with clean filename
                        clean_filename = filename.replace(" ", "_").replace(":", "").replace("🎨", "").replace("📥", "")
                        zip_file.writestr(clean_filename, img_buffer.getvalue())
                
                zip_buffer.seek(0)
                
                # Create download button for zip file
                st.download_button(
                    label="📦 Descarregar ZIP completo",
                    data=zip_buffer.getvalue(),
                    file_name="nano_banana_evento_restaurantes.zip",
                    mime="application/zip",
                    key="zip_download"
                )
                
                etiqueta_total = "imagem" if total_images == 1 else "imagens"
                st.success(f"🎉 ZIP criado com {total_images} {etiqueta_total} em alta qualidade!")
                
            except Exception as e:
                st.error(f"❌ Erro ao criar o ficheiro ZIP: {str(e)}")
                st.info("💡 Tente descarregar as imagens individualmente.")
        
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Footer
    st.markdown("---")

if __name__ == "__main__":
    main()