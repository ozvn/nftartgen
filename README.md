## İndir (Windows — hazır uygulama)

Python kurmadan çalıştırmak için:

**[dist/NFT Art Generator.exe](dist/NFT%20Art%20Generator.exe)** (~51 MB)

İndirdikten sonra çift tıklayın. İlk açılış birkaç saniye sürebilir.

Kaynaktan çalıştırmak: `pip install -r requirements.txt` → `python main.py`  
EXE derlemek: `build_exe.bat`

---

You are an expert Python desktop application developer. I want to build a modern, clean, and highly functional NFT Art Generator desktop application using PySide6 (or PyQt6). 

Please write the full implementation across logical files (e.g., main.py, ui_components.py, generator_engine.py) ensuring best practices, error handling, and a highly responsive UI.

### 🛠 TECHNICAL REQUIREMENTS & LIBRARIES
- Framework: PySide6 (Preferred) or PyQt6
- Image Processing: Pillow (PIL)
- Metadata Handling: csv, json
- Drag and Drop Layouts: Custom QListWidget or QTreeWidget supporting internal move drops to manage layer ordering.

---

### 🎨 USER INTERFACE (UI) DESIGN
The UI should be modern, minimalist, and dark-themed. Divide the interface into 3 clear sections:
1. **Left Panel (Configuration):** - Target Folder Selection Button.
   - Project Global Settings inputs: NFT Base Name (e.g., "CryptoPunk"), Description, External URL Base (e.g., "https://example.com/").
   - Total Supply Input (SpinBox or TextInput for quantity, e.g., 100).
2. **Middle Panel (Layer & Trait Management):**
   - **Main Layers List:** A Drag-and-Drop enabled list showing main trait folders (e.g., Background, Skin, Head). Bottom of the list represents the lowest layer (Background), top represents the highest visual layer.
   - **Traits Detail Table/List:** Clicking on a main layer updates this view. It must list all sub-assets (files like askini.png, bskini.png). 
   - Each sub-asset row must have:
     - Editable Display Name field (defaults to filename without extension, but user can rename it).
     - Weight Input field (Integer, defaults to 1).
     - Calculated Probability Label (dynamically calculates: weight / total_weight_of_this_layer).
3. **Right Panel / Bottom (Execution & Progress):**
   - A prominent "START GENERATION" Button.
   - A clean Progress Bar and a log output console (QPlainTextEdit) to monitor active generation steps and check for DNA duplicates.

---

### ⚙️ CORE SYSTEM LOGIC & FEATURES

#### 1. Directory Structure & Trait Loading
- When a target folder is selected, scan all immediate subdirectories as "Layers".
- Inside each subdirectory, read all `.png` files as "Traits".
- Populate the editable names with the original filename (e.g., "a_skin.png" -> display name: "A Skin"). Allow users to override this name within the app UI without renaming the actual physical file.

#### 2. Weighted Rarity Calculation
- For any given layer, calculate the absolute percentage chance for each trait using the formula:
  Probability = Trait Weight / Sum of all Weights in that specific Layer.
- Real-time Update: Whenever a user modifies a weight value in the UI, instantly recalculate and refresh the calculated probability labels for all traits in that layer.

#### 3. DNA System & Unique Shuffle Prevention
- A "DNA" is a unique text hash or string combination representing the selected traits for a single NFT (e.g., `Background:Blue-Skin:Green-Head:Cap`).
- During the generation loop:
  - Randomly select one trait from each layer based on the configured weights.
  - Construct the DNA string.
  - Check against an in-memory `cache` set of already generated DNAs.
  - If the DNA already exists, reject it, trigger a re-shuffle, and log the duplicate skip event to the console.
  - If unique, add it to the cache and proceed to image creation.
- Maximum Try Guard: Prevent infinite loops if the user requests more NFTs than the mathematical combinations allow (e.g., if total combinations are 50 but user asks for 100, gracefully stop and alert the user).

#### 4. Image Compositing Engine
- Process images sequentially using Pillow.
- Create an output directory inside the target folder named `output/`. Inside it, create two folders: `images/` and `metadata/`.
- Compile layers based strictly on the user's drag-and-drop hierarchy (from bottom layer up to top layer).
- Save composites as transparent `.png` files named `1.png`, `2.png`, `3.png`, etc.

#### 5. Dynamic Metadata Export (CSV)
- Generate a single `metadata.csv` inside `output/metadata/`.
- Format requirements:
  - Token IDs must be sequential integers matching the filename.
  - Name field format: `{Base Name} #{TokenID}` (e.g., "MyNFT #1").
  - The attributes must match the custom names provided in the UI.
- The CSV columns must dynamically map to the layers loaded. Structure example:
  `tokenID,name,description,file_name,external_url,attributes[LayerName1],attributes[LayerName2],...`

---

### ⚠️ ERROR HANDLING & USER EXPERIENCE BEST PRACTICES
- Run the generation engine inside a separate `QThread` or worker thread to prevent the UI from freezing during heavy image processing.
- Use `Signals` to update the progress bar and log console text safely from the worker thread.
- Validate inputs before starting (e.g., throw warning popups if target directory is empty, total supply is 0, or base metadata fields are empty).

Please provide clean, modular, and heavily commented code blocks to build this workflow step-by-step.