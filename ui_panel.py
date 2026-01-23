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

        col.operator("wm.comfyui_generate_model", icon='PLAY')
        col.operator("wm.comfyui_import_model", icon='IMPORT')

        # ---------------------------
        # Status / Progress Section
        # ---------------------------
        status_box = col.box()
        status_box.label(text=f"Status: {scene.comfyui_status}", icon='INFO')
        
        # ---------------------------
        # Log Section (Collapsible)
        # ---------------------------
        row = col.row(align=True)
        log_icon = 'TRIA_DOWN' if scene.comfyui_exp_log else 'TRIA_RIGHT'
        row.prop(scene, "comfyui_exp_log", text="Session Log", icon=log_icon, emboss=False)
        
        if scene.comfyui_exp_log:
            log_box = col.box()
            
            # Display lines individually as labels for better readability
            lines = scene.comfyui_log.split('\n')
            
            # Create a small scroll-like area by limiting display to 8 lines
            for line in lines[:8]: 
                if line.strip():
                    # Pick an icon based on content
                    line_icon = 'INFO'
                    if "[ERROR]" in line.upper() or "EXCEPTION" in line.upper():
                        line_icon = 'ERROR'
                    elif "[STATUS]" in line.upper():
                        line_icon = 'PLAY'
                        
                    log_box.label(text=line, icon=line_icon)

            log_box.operator("wm.comfyui_clear_log", text="Clear Log", icon='X')
        else:
            col.prop(scene, "comfyui_exp_log", text="Log", icon='TEXT')