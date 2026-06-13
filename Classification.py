import os
import csv
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk, ExifTags

class GoProImageLabeler:
    def __init__(self, root):
        self.root = root
        self.root.title("GoPro Seafloor Image Labeler")
        
        self.image_folder = ""
        self.image_files = []
        self.current_index = 0
        self.csv_filename = "seafloor_data.csv"
        self.current_metadata = {}
        
        self.scale = 1.0
        self.base_img = None

        self.setup_ui()
        self.prompt_directory()

    def setup_ui(self):
        self.canvas = tk.Canvas(self.root, width=800, height=600, bg="gray")
        self.canvas.pack(pady=10)

        # Mouse wheel bindings for zooming (Supports Windows, Mac, and Linux)
        self.canvas.bind("<MouseWheel>", self.zoom)
        self.canvas.bind("<Button-4>", self.zoom)
        self.canvas.bind("<Button-5>", self.zoom)
        
        # Click and drag for panning
        self.canvas.bind("<ButtonPress-1>", lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind("<B1-Motion>", lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))

        self.info_label = tk.Label(self.root, text="Load a directory to start...", font=("Arial", 12, "bold"))
        self.info_label.pack(pady=5)

        input_frame = tk.Frame(self.root)
        input_frame.pack(pady=10)

        tk.Label(input_frame, text="Seafloor (1=Sand, 2=Rocks, 3=Seagrass):").grid(row=0, column=0, padx=5)
        self.seafloor_var = tk.StringVar()
        self.seafloor_entry = tk.Entry(input_frame, textvariable=self.seafloor_var, font=("Arial", 14), width=10)
        self.seafloor_entry.grid(row=0, column=1, padx=5)
        self.seafloor_entry.bind('<Return>', self.advance_from_seafloor)

        tk.Label(input_frame, text="TOS (P/C):").grid(row=0, column=2, padx=5)
        self.tos_var = tk.StringVar()
        self.tos_entry = tk.Entry(input_frame, textvariable=self.tos_var, font=("Arial", 14), width=5, state='disabled')
        self.tos_entry.grid(row=0, column=3, padx=5)
        self.tos_entry.bind('<Return>', self.advance_from_tos)

        tk.Label(input_frame, text="TOO (Label/Space):").grid(row=0, column=4, padx=5)
        self.too_var = tk.StringVar()
        self.too_entry = tk.Entry(input_frame, textvariable=self.too_var, font=("Arial", 14), width=15)
        self.too_entry.grid(row=0, column=5, padx=5)
        self.too_entry.bind('<Return>', self.save_and_next)

        self.btn_next = tk.Button(self.root, text="Save & Next Image", command=self.save_and_next, bg="green", fg="white", font=("Arial", 12, "bold"))
        self.btn_next.pack(pady=10)

    def zoom(self, event):
        if event.num == 4 or getattr(event, 'delta', 0) > 0:
            self.scale *= 1.1
        elif event.num == 5 or getattr(event, 'delta', 0) < 0:
            self.scale *= 0.9
        self.display_image()

    def display_image(self):
        if not self.base_img: return
        
        new_size = (max(1, int(self.base_img.width * self.scale)), max(1, int(self.base_img.height * self.scale)))
        resized = self.base_img.resize(new_size, Image.Resampling.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(resized)
        
        self.canvas.delete("all")
        self.canvas.create_image(400, 300, image=self.tk_image, anchor="center")

    def advance_from_seafloor(self, event=None):
        if '3' in self.seafloor_var.get():
            self.tos_entry.config(state='normal')
            self.tos_entry.focus_set()
        else:
            self.tos_var.set("")
            self.tos_entry.config(state='disabled')
            self.too_entry.focus_set()

    def advance_from_tos(self, event=None):
        self.too_entry.focus_set()

    def prompt_directory(self):
        self.image_folder = filedialog.askdirectory(title="Select Folder with GoPro Photos")
        if not self.image_folder:
            messagebox.showerror("Error", "No folder selected. Closing application.")
            self.root.destroy()
            return
        
        supported_formats = ('.jpg', '.jpeg', '.png')
        self.image_files = [f for f in os.listdir(self.image_folder) if f.lower().endswith(supported_formats)]
        
        if not self.image_files:
            messagebox.showerror("Error", "No images found in the selected folder.")
            self.root.destroy()
            return
        
        self.ensure_csv_headers()
        self.load_current_image()

    def ensure_csv_headers(self):
        file_exists = os.path.isfile(self.csv_filename)
        with open(self.csv_filename, mode='a', newline='') as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(["File Name", "GPS Coordinates", "Time", "Seafloor", "TOS", "TOO"])

    def extract_metadata(self, image_path):
        metadata = {"GPS": "Unknown", "Time": "Unknown"}
        try:
            img = Image.open(image_path)
            exif_data = img._getexif()
            if not exif_data: return metadata

            exif = {ExifTags.TAGS.get(k, k): v for k, v in exif_data.items()}
            
            if "DateTimeOriginal" in exif:
                metadata["Time"] = exif["DateTimeOriginal"]

            if "GPSInfo" in exif:
                gps_info = {ExifTags.GPSTAGS.get(k, k): v for k, v in exif["GPSInfo"].items()}
                lat = self.convert_to_degrees(gps_info.get("GPSLatitude"))
                lon = self.convert_to_degrees(gps_info.get("GPSLongitude"))
                lat_ref = gps_info.get("GPSLatitudeRef", "N")
                lon_ref = gps_info.get("GPSLongitudeRef", "E")
                
                if lat and lon:
                    if lat_ref != "N": lat = -lat
                    if lon_ref != "E": lon = -lon
                    metadata["GPS"] = f"{lat:.6f}, {lon:.6f}"
        except:
            pass
        return metadata

    def convert_to_degrees(self, value):
        if not value: return None
        try:
            return float(value[0]) + (float(value[1]) / 60.0) + (float(value[2]) / 3600.0)
        except:
            return None

    def load_current_image(self):
        if self.current_index >= len(self.image_files):
            messagebox.showinfo("Done", f"All images processed! Data saved to {self.csv_filename}")
            self.root.destroy()
            return

        filename = self.image_files[self.current_index]
        image_path = os.path.join(self.image_folder, filename)
        
        self.current_metadata = self.extract_metadata(image_path)
        
        img = Image.open(image_path)
        img.thumbnail((800, 600))
        self.base_img = img 
        self.scale = 1.0 
        
        self.display_image()
        self.info_label.config(text=f"Image {self.current_index + 1} of {len(self.image_files)}: {filename}")

        self.seafloor_var.set("")
        self.tos_var.set("")
        self.too_var.set("")
        self.tos_entry.config(state='disabled')
        self.seafloor_entry.focus_set()

    def save_and_next(self, event=None):
        seafloor = self.seafloor_var.get().strip()
        tos = self.tos_var.get().strip().upper()
        too = self.too_var.get()
        if too.strip() == "": too = "" 

        if not seafloor:
            messagebox.showwarning("Input Required", "Please enter a Seafloor classification before saving.")
            self.seafloor_entry.focus_set()
            return

        with open(self.csv_filename, mode='a', newline='') as file:
            writer = csv.writer(file)
            writer.writerow([
                self.image_files[self.current_index], 
                self.current_metadata["GPS"], 
                self.current_metadata["Time"], 
                seafloor, tos, too
            ])

        self.current_index += 1
        self.load_current_image()

if __name__ == "__main__":
    root = tk.Tk()
    app = GoProImageLabeler(root)
    root.mainloop()
    