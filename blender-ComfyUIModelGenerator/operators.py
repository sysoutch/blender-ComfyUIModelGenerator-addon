import bpy
import math
import threading
import json
import requests
import os
import time
import queue
from bpy_extras.io_utils import ImportHelper

_status_queue = queue.Queue()
_model_info_queue = queue.Queue()
_log_queue = queue.Queue()

# ------------------------------
# Scene property update functions
# ------------------------------
def update_input_preview(self, context):
    scene = context.scene
    path = scene.comfyui_input_image
    scene.comfyui_input_preview_path = path if os.path.exists(path) else ""
    for area in context.screen.areas:
        if area.type == 'VIEW_3D':
            area.tag_redraw()

def update_comfyui_input_image(self, context):
    path = self.comfyui_input_image
    if path and os.path.exists(path):
        try:
            img = bpy.data.images.load(path, check_existing=True)
            context.scene.comfyui_preview_image = img
        except Exception as e:
            print(f"Failed to load preview: {e}")
            context.scene.comfyui_preview_image = None
    else:
        context.scene.comfyui_preview_image = None

# ------------------------------
# Scene properties registration
# ------------------------------
def register_scene_props():
    bpy.types.Scene.comfyui_server_url = bpy.props.StringProperty(default="http://localhost:8188")
    bpy.types.Scene.comfyui_workflow_path = bpy.props.StringProperty(default="", subtype='FILE_PATH')

    bpy.types.Scene.comfyui_input_image = bpy.props.StringProperty(
        name="Input Image",
        subtype='FILE_PATH',
        update=update_comfyui_input_image
    )

    bpy.types.Scene.comfyui_preview_image = bpy.props.PointerProperty(
        type=bpy.types.Image,
        name="ComfyUI Input Preview"
    )
    bpy.types.Scene.comfyui_exp_warning = bpy.props.BoolProperty(name="Expand Warning", default=True)
    bpy.types.Scene.comfyui_exp_log = bpy.props.BoolProperty(name="Expand Log", default=True)
    bpy.types.Scene.comfyui_status = bpy.props.StringProperty(default="Ready")
    bpy.types.Scene.comfyui_progress = bpy.props.StringProperty(default="")
    bpy.types.Scene.comfyui_model_info = bpy.props.StringProperty(default="")
    bpy.types.Scene.comfyui_log = bpy.props.StringProperty(default="")

def unregister_scene_props():
    del bpy.types.Scene.comfyui_exp_warning
    del bpy.types.Scene.comfyui_exp_log
    del bpy.types.Scene.comfyui_server_url
    del bpy.types.Scene.comfyui_workflow_path
    del bpy.types.Scene.comfyui_input_image
    del bpy.types.Scene.comfyui_preview_image
    del bpy.types.Scene.comfyui_status
    del bpy.types.Scene.comfyui_progress
    del bpy.types.Scene.comfyui_model_info
    del bpy.types.Scene.comfyui_log

# ------------------------------
# Queue / Logging functions
# ------------------------------
def set_status(status, progress=""):
    _status_queue.put((status, progress))
    _log_queue.put(f"[STATUS] {status} | {progress}")

def set_model_info(model_info: dict):
    _model_info_queue.put(model_info)
    _log_queue.put(f"[MODEL INFO] {model_info}")

def log(message):
    _log_queue.put(f"[LOG] {message}")

def process_queues():
    scene = bpy.context.scene
    try:
        while not _status_queue.empty():
            status, progress = _status_queue.get_nowait()
            scene.comfyui_status = status
            scene.comfyui_progress = progress
        while not _model_info_queue.empty():
            info = _model_info_queue.get_nowait()
            scene.comfyui_model_info = json.dumps(info)
        while not _log_queue.empty():
            entry = _log_queue.get_nowait()
            scene.comfyui_log += entry + "\n"
    except Exception as e:
        print(f"[ComfyUI] Queue error: {e}")
    return 0.5

def start_queue_timer():
    if not hasattr(bpy.app.timers, "_comfyui_timer_running"):
        bpy.app.timers.register(process_queues, first_interval=0.5)
        bpy.app.timers._comfyui_timer_running = True

# ------------------------------
# Threaded model generation
# ------------------------------
def generate_model_thread(server_url, workflow_path, input_image):
    try:
        scene = bpy.context.scene
        scene.comfyui_log = ""
        set_status("Loading workflow...", "")
        with open(workflow_path, "r") as f:
            workflow_data = json.load(f)

        if "204" in workflow_data and "inputs" in workflow_data["204"]:
            workflow_data["204"]["inputs"]["image"] = input_image

        wrapper = {"prompt": workflow_data, "client_id": "ai-creative-studio-node"}
        set_status("Sending to ComfyUI...", "")
        r = requests.post(f"{server_url}/prompt", json=wrapper)
        if r.status_code != 200:
            set_status(f"Error {r.status_code}", r.text[:100])
            return

        prompt_id = r.json()["prompt_id"]
        set_status("Processing...", f"Prompt ID {prompt_id}")
        log(f"Prompt sent: {prompt_id}")

        model_info = wait_for_completion(server_url, prompt_id)
        if model_info:
            set_model_info(model_info)
            set_status("Ready to import", model_info["filename"])
            log(f"Model ready: {model_info['filename']}")

            download_url = model_info["model_url"]
            temp_file = os.path.join(bpy.app.tempdir, model_info['filename'])
            r = requests.get(download_url)
            if r.status_code == 200:
                with open(temp_file, "wb") as f:
                    f.write(r.content)
                bpy.app.timers.register(lambda: import_model_file(temp_file))
            else:
                set_status("Error", f"Download failed: {r.status_code}")
                log(f"Download failed: {r.status_code}")
        else:
            set_status("Error", "Generation timed out")
            log("Generation timed out")
    except Exception as e:
        set_status("Error", str(e))
        log(f"Generation exception: {e}")

def wait_for_completion(server_url, prompt_id):
    import time
    import requests
    max_tries = 60
    delay = 5
    candidate_nodes = ["221"]

    for i in range(max_tries):
        try:
            set_status("Processing...", f"Checking completion ({i+1}/{max_tries})")
            r = requests.get(f"{server_url}/history/{prompt_id}")
            if r.status_code != 200:
                log(f"History check failed ({r.status_code}), retrying...")
                time.sleep(delay)
                continue

            hist = r.json()
            if prompt_id in hist and "outputs" in hist[prompt_id]:
                outputs = hist[prompt_id]["outputs"]
                for node_id in candidate_nodes:
                    node = outputs.get(node_id)
                    if node and "result" in node and node["result"]:
                        model_path = node["result"][0]
                        if not model_path:
                            continue
                        if "\\" in model_path:
                            subfolder, filename = model_path.split("\\", 1)
                        else:
                            subfolder, filename = "", model_path

                        return {
                            "filename": filename,
                            "subfolder": subfolder,
                            "type": "output",
                            "model_url": f"{server_url}/view?filename={filename}&subfolder={subfolder}&type=output"
                        }
            time.sleep(delay)
        except Exception as e:
            log(f"Error during completion check: {e}")
            break
    return None

def import_model_file(filepath):
    try:
        ext = filepath.split('.')[-1].lower()
        if ext == "glb":
            bpy.ops.import_scene.gltf(filepath=filepath)
        elif ext == "obj":
            bpy.ops.import_scene.obj(filepath=filepath)
        elif ext == "fbx":
            bpy.ops.import_scene.fbx(filepath=filepath)
        else:
            bpy.ops.import_scene.gltf(filepath=filepath)
        set_status("Imported successfully", os.path.basename(filepath))
        log(f"Imported {os.path.basename(filepath)} successfully")
    except Exception as e:
        set_status("Import Error", str(e))
        log(f"Import failed: {e}")

# ------------------------------
# Operators
# ------------------------------
class ComfyUIGenerateOperator(bpy.types.Operator):
    bl_idname = "wm.comfyui_generate_model"
    bl_label = "Generate Model"

    def execute(self, context):
        start_queue_timer()
        scene = context.scene
        if not scene.comfyui_server_url or not scene.comfyui_workflow_path or not os.path.exists(scene.comfyui_workflow_path):
            self.report({'ERROR'}, "Server URL or workflow invalid")
            return {'CANCELLED'}
        threading.Thread(target=generate_model_thread, args=(
            scene.comfyui_server_url,
            scene.comfyui_workflow_path,
            scene.comfyui_input_image
        ), daemon=True).start()
        return {'FINISHED'}

class ComfyUIImportOperator(bpy.types.Operator, ImportHelper):
    bl_idname = "wm.comfyui_import_model"
    bl_label = "Import Model"

    def execute(self, context):
        scene = context.scene
        if not scene.comfyui_model_info:
            self.report({'ERROR'}, "No model info to import")
            return {'CANCELLED'}
        model_info = json.loads(scene.comfyui_model_info)
        download_url = model_info["model_url"]
        temp_file = os.path.join(bpy.app.tempdir, model_info['filename'])
        try:
            r = requests.get(download_url)
            if r.status_code != 200:
                raise Exception(f"Download failed: {r.status_code}")
            with open(temp_file, "wb") as f:
                f.write(r.content)
            import_model_file(temp_file)
        except Exception as e:
            set_status("Import Error", str(e))
            log(f"Import failed: {e}")
        return {'FINISHED'}

class ComfyUIImportLocalOperator(bpy.types.Operator, ImportHelper):
    bl_idname = "wm.comfyui_import_local_model"
    bl_label = "Import Local Model"
    filename_ext = ".glb;.obj;.fbx"

    def execute(self, context):
        filepath = self.filepath
        if not os.path.exists(filepath):
            self.report({'ERROR'}, f"File not found: {filepath}")
            return {'CANCELLED'}
        import_model_file(filepath)
        return {'FINISHED'}

class ComfyUIClearLogOperator(bpy.types.Operator):
    bl_idname = "wm.comfyui_clear_log"
    bl_label = "Clear Log"

    def execute(self, context):
        context.scene.comfyui_log = ""
        return {'FINISHED'}

# ------------------------------
# Operator classes list
# ------------------------------
classes = [
    ComfyUIGenerateOperator,
    ComfyUIClearLogOperator,
    ComfyUIImportOperator,
    ComfyUIImportLocalOperator
]
