import bpy

class ComfyUIPanel(bpy.types.Panel):
    bl_label = "ComfyUI Generator"
    bl_idname = "VIEW3D_PT_comfyui_generator"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "ComfyUI"

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        # Add scrollability by setting the column to be a scrollable layout
        col = layout.column(align=True)

        # ---------------------------
        # ComfyUI Generator Section
        # ---------------------------
        col.label(text="ComfyUI Generator")
        col.prop(scene, "comfyui_server_url", text="Server URL")
        col.prop(scene, "comfyui_workflow_path", text="Workflow File")
        col.prop(scene, "comfyui_input_image", text="Input Image")

        if scene.comfyui_preview_image:
            col.template_preview(scene.comfyui_preview_image, show_buttons=False)

        col.operator("wm.comfyui_generate_model", icon='PLAY')
        col.operator("wm.comfyui_import_model", icon='IMPORT')
        col.operator("wm.comfyui_import_local_model", icon='FILE_FOLDER')

        # ---------------------------
        # Warning Box Section (Collapsible)
        # ---------------------------
        if scene.comfyui_exp_warning:
            warning_box = col.box()
            warning_box.label(text="⚠️ Warning:", icon='ERROR')
            warning_box.label(text="Merge your original mesh and then continue remeshing on a duplicate.")
            warning_box.label(text="If textures get messed up when merging, convert tris to quads first and try again.")
            warning_box.operator("wm.comfyui_duplicate_object", text="Duplicate Selected Object", icon='DUPLICATE')
        else:
            col.prop(scene, "comfyui_exp_warning", text="⚠️ Warning", icon='ERROR')

        # ---------------------------
        # Status / Progress Section
        # ---------------------------
        col.label(text=f"Status: {scene.comfyui_status}")
        if scene.comfyui_progress:
            col.label(text=f"Progress: {scene.comfyui_progress}")

        # ---------------------------
        # Log Section (Collapsible)
        # ---------------------------
        if scene.comfyui_exp_log:
            log_box = col.box()
            log_box.label(text="Log:")
            log_box.prop(scene, "comfyui_log", text="")
            log_box.operator("wm.comfyui_clear_log", text="Clear Log", icon='X')
        else:
            col.prop(scene, "comfyui_exp_log", text="Log", icon='TEXT')