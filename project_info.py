import os

OUTPUT_FILE = "project_structure.txt"

def list_files(start_path):
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for root, dirs, files in os.walk(start_path):
            level = root.replace(start_path, '').count(os.sep)
            indent = ' ' * 4 * level
            f.write(f"{indent}[DIR] {os.path.basename(root)}\n")

            subindent = ' ' * 4 * (level + 1)
            for file in files:
                f.write(f"{subindent}{file}\n")

if __name__ == "__main__":
    list_files(".")
    print(f"✅ Project structure saved to {OUTPUT_FILE}")