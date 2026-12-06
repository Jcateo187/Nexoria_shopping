"""Admin Inventory Create/Update Modal with Image URL and Delete Confirmation Dialog."""

import reflex as rx

from it_elective_project.state.inventory_state import InventoryState

ITEM_CATEGORIES: list[str] = [
    "Electronics",
    "Peripherals",
    "Networking",
    "Storage",
    "Accessories",
]


LOCAL_IMAGE_FILE_HANDLER_SCRIPT = """
window.handleAdminLocalFileChange = function(inputEl) {
    var file = inputEl && inputEl.files && inputEl.files[0];
    if (!file) return;
    if (!file.type || file.type.indexOf('image/') !== 0) {
        window._pickedAdminImage = 'ERR|Please select a valid image file (PNG, JPG, WEBP, GIF).';
        var btnErr = document.getElementById('admin-apply-local-image-btn');
        if (btnErr) btnErr.click();
        return;
    }
    var reader = new FileReader();
    reader.onerror = function() {
        window._pickedAdminImage = 'ERR|Failed to read local image file.';
        var btnErr = document.getElementById('admin-apply-local-image-btn');
        if (btnErr) btnErr.click();
    };
    reader.onload = function(ev) {
        var img = new Image();
        img.onerror = function() {
            window._pickedAdminImage = 'ERR|Invalid or corrupted image file.';
            var btnErr = document.getElementById('admin-apply-local-image-btn');
            if (btnErr) btnErr.click();
        };
        img.onload = function() {
            var maxDim = 640;
            var w = img.width;
            var h = img.height;
            if (w > maxDim || h > maxDim) {
                if (w > h) {
                    h = Math.round((h * maxDim) / w);
                    w = maxDim;
                } else {
                    w = Math.round((w * maxDim) / h);
                    h = maxDim;
                }
            }
            var canvas = document.createElement('canvas');
            canvas.width = w;
            canvas.height = h;
            var ctx = canvas.getContext('2d');
            ctx.drawImage(img, 0, 0, w, h);
            var dataUrl = canvas.toDataURL('image/jpeg', 0.86);
            window._pickedAdminImage = 'OK|' + file.name + '|' + dataUrl;
            inputEl.value = '';
            var btnOk = document.getElementById('admin-apply-local-image-btn');
            if (btnOk) btnOk.click();
        };
        img.src = ev.target.result;
    };
    reader.readAsDataURL(file);
};
"""


def inventory_item_modal() -> rx.Component:
    """Nexoria-themed Dialog for adding or editing an inventory product with native local file input."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.script(LOCAL_IMAGE_FILE_HANDLER_SCRIPT),
                rx.hstack(
                    rx.box(
                        rx.icon(
                            rx.cond(InventoryState.is_edit_mode, "pencil", "plus"),
                            size=18,
                            color="white",
                        ),
                        padding="8px",
                        border_radius="10px",
                        background="linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                    ),
                    rx.dialog.title(
                        rx.cond(
                            InventoryState.is_edit_mode,
                            "Edit Product",
                            "Add Product",
                        ),
                        margin="0",
                        size="4",
                    ),
                    spacing="3",
                    align="center",
                ),
                rx.cond(
                    InventoryState.form_error != "",
                    rx.callout(
                        InventoryState.form_error,
                        icon="circle-alert",
                        color_scheme="red",
                        size="1",
                        width="100%",
                    ),
                    rx.fragment(),
                ),
                rx.grid(
                    rx.vstack(
                        rx.text("SKU *", size="2", weight="medium"),
                        rx.input(
                            placeholder="NX-1005",
                            value=InventoryState.form_sku,
                            on_change=InventoryState.set_form_sku,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    rx.vstack(
                        rx.text("Category *", size="2", weight="medium"),
                        rx.select(
                            ITEM_CATEGORIES,
                            value=InventoryState.form_category,
                            on_change=InventoryState.set_form_category,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    columns=rx.breakpoints(initial="1", sm="2"),
                    spacing="3",
                    width="100%",
                ),
                rx.vstack(
                    rx.text("Product Name *", size="2", weight="medium"),
                    rx.input(
                        placeholder="Product title",
                        value=InventoryState.form_name,
                        on_change=InventoryState.set_form_name,
                        width="100%",
                    ),
                    spacing="1",
                    width="100%",
                ),
                rx.hstack(
                    rx.box(
                        rx.image(
                            src=InventoryState.form_image_url,
                            width="64px",
                            height="64px",
                            border_radius="12px",
                            object_fit="cover",
                        ),
                        border="1px solid #2D3D5C",
                        border_radius="12px",
                        overflow="hidden",
                        flex_shrink="0",
                    ),
                    rx.vstack(
                        rx.hstack(
                            rx.text("Product Image (Local File)", size="2", weight="medium"),
                            rx.spacer(),
                            rx.badge(
                                InventoryState.form_image_filename,
                                color_scheme="jade",
                                variant="soft",
                                size="1",
                            ),
                            width="100%",
                            align="center",
                            wrap="wrap",
                            spacing="1",
                        ),
                        rx.box(
                            rx.button(
                                rx.icon("folder-open", size=16),
                                rx.cond(
                                    InventoryState.is_uploading_image,
                                    "Loading Local Image...",
                                    "Choose Image from Computer",
                                ),
                                width="100%",
                                size="2",
                                variant="soft",
                                color_scheme="jade",
                                loading=InventoryState.is_uploading_image,
                                cursor="pointer",
                                type="button",
                            ),
                            rx.el.input(
                                id="admin-local-file-input",
                                type="file",
                                accept="image/*",
                                on_change=rx.call_script(
                                    "window.handleAdminLocalFileChange(document.getElementById('admin-local-file-input'))"
                                ),
                                style={
                                    "position": "absolute",
                                    "top": "0",
                                    "left": "0",
                                    "width": "100%",
                                    "height": "100%",
                                    "opacity": "0",
                                    "cursor": "pointer",
                                    "zIndex": "10",
                                },
                            ),
                            rx.button(
                                "Apply Image",
                                id="admin-apply-local-image-btn",
                                on_click=InventoryState.sync_picked_local_image,
                                style={
                                    "display": "none",
                                },
                            ),
                            position="relative",
                            width="100%",
                        ),
                        spacing="2",
                        width="100%",
                    ),
                    spacing="3",
                    align="center",
                    width="100%",
                ),
                rx.vstack(
                    rx.text("Description", size="2", weight="medium"),
                    rx.text_area(
                        placeholder="Short product details...",
                        value=InventoryState.form_description,
                        on_change=InventoryState.set_form_description,
                        width="100%",
                        rows="2",
                    ),
                    spacing="1",
                    width="100%",
                ),
                rx.grid(
                    rx.vstack(
                        rx.text("Price (₱) *", size="2", weight="medium"),
                        rx.input(
                            value=InventoryState.form_price,
                            on_change=InventoryState.set_form_price,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    rx.vstack(
                        rx.text("Stock *", size="2", weight="medium"),
                        rx.input(
                            value=InventoryState.form_stock,
                            on_change=InventoryState.set_form_stock,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    rx.vstack(
                        rx.text("Low Stock <=", size="2", weight="medium"),
                        rx.input(
                            value=InventoryState.form_low_threshold,
                            on_change=InventoryState.set_form_low_threshold,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    rx.vstack(
                        rx.text("Over-Stock >=", size="2", weight="medium"),
                        rx.input(
                            value=InventoryState.form_over_threshold,
                            on_change=InventoryState.set_form_over_threshold,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    columns=rx.breakpoints(initial="2", sm="4"),
                    spacing="2",
                    width="100%",
                ),
                rx.hstack(
                    rx.switch(
                        checked=InventoryState.form_is_active,
                        on_change=InventoryState.set_form_is_active,
                        color_scheme="indigo",
                    ),
                    rx.text("Active Item", size="2", weight="medium"),
                    spacing="2",
                    align="center",
                    width="100%",
                ),
                rx.hstack(
                    rx.dialog.close(
                        rx.button("Cancel", variant="outline", color_scheme="gray"),
                    ),
                    rx.button(
                        rx.icon("check", size=16),
                        rx.cond(InventoryState.is_edit_mode, "Save Changes", "Create"),
                        style={
                            "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                            "color": "white",
                            "cursor": "pointer",
                        },
                        loading=InventoryState.is_saving_item,
                        on_click=InventoryState.save_inventory_item,
                    ),
                    justify="end",
                    spacing="3",
                    width="100%",
                    padding_top="6px",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="500px",
            width="94vw",
            max_height="90dvh",
            overflow_y="auto",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=InventoryState.show_item_modal,
        on_open_change=InventoryState.set_show_item_modal,
    )


def delete_confirmation_modal() -> rx.Component:
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.dialog.title("Delete Product?", margin="0", size="4"),
                rx.hstack(
                    rx.badge(InventoryState.deleting_item_sku, color_scheme="indigo"),
                    rx.text(InventoryState.deleting_item_name, weight="bold", size="2"),
                    spacing="2",
                    align="center",
                ),
                rx.hstack(
                    rx.dialog.close(
                        rx.button("Cancel", variant="outline", color_scheme="gray"),
                    ),
                    rx.button(
                        "Delete",
                        style={"background": "#EF4444", "color": "white", "cursor": "pointer"},
                        loading=InventoryState.is_deleting_item,
                        on_click=InventoryState.execute_delete_item,
                    ),
                    justify="end",
                    spacing="3",
                    width="100%",
                    padding_top="8px",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="380px",
            width="92vw",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=InventoryState.show_delete_modal,
        on_open_change=InventoryState.set_show_delete_modal,
    )
