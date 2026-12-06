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
    """Nexoria-themed Dialog for adding or editing an inventory product (Enter key submits)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.form(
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
                                name="form_sku",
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
                            name="form_name",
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
                                    name="admin_local_file_input",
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
                                    type="button",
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
                            name="form_description",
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
                                name="form_price",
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
                                name="form_stock",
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
                                name="form_low_threshold",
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
                                name="form_over_threshold",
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
                        rx.text(
                            rx.cond(
                                InventoryState.form_is_active,
                                "Active",
                                "Archived",
                            ),
                            size="2",
                            weight="medium",
                        ),
                        spacing="2",
                        align="center",
                        width="100%",
                    ),
                    rx.hstack(
                        rx.dialog.close(
                            rx.button(
                                "Cancel",
                                type="button",
                                variant="outline",
                                color_scheme="gray",
                                cursor="pointer",
                            ),
                        ),
                        rx.button(
                            rx.icon("check", size=16),
                            rx.cond(InventoryState.is_edit_mode, "Save Changes", "Create"),
                            type="submit",
                            style={
                                "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                                "color": "white",
                                "cursor": "pointer",
                            },
                            loading=InventoryState.is_saving_item,
                        ),
                        justify="end",
                        spacing="3",
                        width="100%",
                        padding_top="6px",
                    ),
                    spacing="3",
                    width="100%",
                ),
                on_submit=InventoryState.save_inventory_item,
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
                rx.dialog.title("Delete Product Permanently?", margin="0", size="4"),
                rx.hstack(
                    rx.badge(InventoryState.deleting_item_sku, color_scheme="indigo"),
                    rx.text(InventoryState.deleting_item_name, weight="bold", size="2"),
                    spacing="2",
                    align="center",
                    wrap="wrap",
                ),
                rx.text(
                    rx.cond(
                        InventoryState.deleting_item_is_active,
                        "Archive to hide from the store, or delete permanently.",
                        "This action cannot be undone.",
                    ),
                    size="2",
                    color="#94A3B8",
                ),
                rx.flex(
                    rx.dialog.close(
                        rx.button(
                            "Cancel",
                            variant="outline",
                            color_scheme="gray",
                            cursor="pointer",
                        ),
                    ),
                    rx.cond(
                        InventoryState.deleting_item_is_active,
                        rx.button(
                            rx.icon("archive", size=14),
                            "Archive Instead",
                            variant="soft",
                            color_scheme="amber",
                            on_click=InventoryState.archive_from_delete_modal,
                            cursor="pointer",
                        ),
                        rx.fragment(),
                    ),
                    rx.button(
                        rx.icon("trash-2", size=14),
                        "Delete Permanently",
                        style={"background": "#EF4444", "color": "white", "cursor": "pointer"},
                        loading=InventoryState.is_deleting_item,
                        on_click=InventoryState.execute_delete_item,
                    ),
                    justify="end",
                    gap="2",
                    wrap="wrap",
                    width="100%",
                    padding_top="8px",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="440px",
            width="92vw",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=InventoryState.show_delete_modal,
        on_open_change=InventoryState.set_show_delete_modal,
    )


def delete_order_confirmation_modal() -> rx.Component:
    """Confirmation dialog preventing accidental 1-click deletion of customer orders."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.dialog.title("Delete Order?", margin="0", size="4"),
                rx.hstack(
                    rx.badge(InventoryState.deleting_order_number, color_scheme="indigo"),
                    spacing="2",
                    align="center",
                ),
                rx.text(
                    "Deleting a Pending or Processing order will automatically restore its reserved stock. This action cannot be undone.",
                    size="2",
                    color="#94A3B8",
                ),
                rx.hstack(
                    rx.dialog.close(
                        rx.button(
                            "Cancel",
                            variant="outline",
                            color_scheme="gray",
                            cursor="pointer",
                        ),
                    ),
                    rx.button(
                        rx.icon("trash-2", size=14),
                        "Delete Order",
                        style={"background": "#EF4444", "color": "white", "cursor": "pointer"},
                        on_click=InventoryState.execute_delete_order,
                    ),
                    justify="end",
                    spacing="2",
                    width="100%",
                    padding_top="6px",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="400px",
            width="92vw",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=InventoryState.show_delete_order_modal,
        on_open_change=InventoryState.set_show_delete_order_modal,
    )


def admin_order_detail_modal() -> rx.Component:
    """Clean itemized order details modal for Admin inspection."""
    o = InventoryState.selected_order
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.hstack(
                    rx.box(
                        rx.icon("receipt", size=18, color="white"),
                        padding="8px",
                        border_radius="10px",
                        background="linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                    ),
                    rx.vstack(
                        rx.hstack(
                            rx.dialog.title(o["order_number"], margin="0", size="4", color="white"),
                            rx.icon_button(
                                rx.icon("copy", size=13),
                                size="1",
                                variant="ghost",
                                color_scheme="gray",
                                title="Copy Order #",
                                on_click=[
                                    rx.set_clipboard(o["order_number"]),
                                    rx.toast.success("Order number copied"),
                                ],
                                cursor="pointer",
                            ),
                            rx.cond(
                                o["is_new_order"],
                                rx.badge("NEW", color_scheme="jade", variant="solid", size="1", radius="full"),
                                rx.fragment(),
                            ),
                            spacing="1",
                            align="center",
                        ),
                        rx.hstack(
                            rx.icon("clock", size=11, color="#64748B"),
                            rx.text(o["created_at_fmt"], size="1", color="#94A3B8"),
                            rx.cond(
                                o["created_at_ago"] != "",
                                rx.text(
                                    f"• {o['created_at_ago']}",
                                    size="1",
                                    color="#818CF8",
                                    weight="medium",
                                ),
                                rx.fragment(),
                            ),
                            spacing="1",
                            align="center",
                            wrap="wrap",
                        ),
                        spacing="0",
                        align="start",
                    ),
                    rx.spacer(),
                    rx.badge(o["status"], color_scheme="indigo", variant="soft", size="2"),
                    width="100%",
                    align="center",
                    spacing="3",
                ),
                rx.divider(border_color="#24314A"),
                rx.vstack(
                    rx.text("Customer", size="1", weight="bold", color="#64748B"),
                    rx.text(o["customer_name"], size="2", weight="bold", color="white"),
                    rx.text(o["customer_email"], size="1", color="#94A3B8"),
                    rx.hstack(
                        rx.icon("map-pin", size=13, color="#34D399"),
                        rx.text(o["delivery_location"], size="2", color="#34D399"),
                        spacing="1",
                        align="center",
                    ),
                    spacing="1",
                    align="start",
                    width="100%",
                ),
                rx.divider(border_color="#24314A"),
                rx.vstack(
                    rx.text("Items Ordered", size="1", weight="bold", color="#64748B"),
                    rx.text(o["items_summary"], size="2", color="#E2E8F0"),
                    rx.cond(
                        o["notes"] != "",
                        rx.text(f"Note: {o['notes']}", size="1", color="#94A3B8"),
                        rx.fragment(),
                    ),
                    spacing="1",
                    align="start",
                    width="100%",
                ),
                rx.divider(border_color="#24314A"),
                rx.hstack(
                    rx.badge(o["payment_method"], color_scheme="teal", variant="soft", size="2"),
                    rx.spacer(),
                    rx.vstack(
                        rx.text(f"Total ({o['total_items']} items)", size="1", color="#94A3B8"),
                        rx.text(o["total_amount_fmt"], size="5", weight="bold", color="#FBBF24"),
                        spacing="0",
                        align="end",
                    ),
                    width="100%",
                    align="center",
                ),
                rx.hstack(
                    rx.match(
                        o["status"],
                        (
                            "Pending",
                            rx.button(
                                rx.icon("play", size=14),
                                "Process Order",
                                variant="soft",
                                color_scheme="blue",
                                on_click=InventoryState.change_order_status(o["id"], "Processing"),
                                cursor="pointer",
                            ),
                        ),
                        (
                            "Processing",
                            rx.button(
                                rx.icon("check-check", size=14),
                                "Mark Delivered",
                                variant="soft",
                                color_scheme="green",
                                on_click=InventoryState.change_order_status(o["id"], "Completed"),
                                cursor="pointer",
                            ),
                        ),
                        rx.fragment(),
                    ),
                    rx.spacer(),
                    rx.dialog.close(
                        rx.button(
                            "Close",
                            variant="soft",
                            color_scheme="gray",
                            cursor="pointer",
                        ),
                    ),
                    align="center",
                    width="100%",
                    padding_top="4px",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="460px",
            width="94vw",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=InventoryState.show_order_detail_modal,
        on_open_change=InventoryState.set_show_order_detail_modal,
    )


def admin_pin_settings_modal() -> rx.Component:
    """Modal allowing Admins to update the database-stored `/admin-signup` PIN."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.form(
                rx.vstack(
                    rx.hstack(
                        rx.box(
                            rx.icon("key-round", size=18, color="white"),
                            padding="8px",
                            border_radius="10px",
                            background="linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                        ),
                        rx.vstack(
                            rx.dialog.title(
                                "Admin Sign-Up PIN",
                                margin="0",
                                size="4",
                                color="white",
                            ),
                            rx.text(
                                "Stored in Supabase for new admin account registration",
                                size="1",
                                color="#94A3B8",
                            ),
                            spacing="0",
                            align="start",
                        ),
                        spacing="3",
                        align="center",
                        width="100%",
                    ),
                    rx.cond(
                        InventoryState.pin_modal_error != "",
                        rx.callout(
                            InventoryState.pin_modal_error,
                            icon="triangle-alert",
                            color_scheme="red",
                            size="1",
                            width="100%",
                        ),
                        rx.fragment(),
                    ),
                    rx.vstack(
                        rx.text("Current PIN *", size="2", weight="medium", color="#E2E8F0"),
                        rx.input(
                            name="pin_current_input",
                            type="password",
                            placeholder="Enter current PIN",
                            value=InventoryState.pin_current_input,
                            on_change=InventoryState.set_pin_current_input,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    rx.vstack(
                        rx.text("New PIN (4–16 chars) *", size="2", weight="medium", color="#E2E8F0"),
                        rx.input(
                            name="pin_new_input",
                            type="password",
                            placeholder="Enter new PIN",
                            value=InventoryState.pin_new_input,
                            on_change=InventoryState.set_pin_new_input,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    rx.vstack(
                        rx.text("Confirm New PIN *", size="2", weight="medium", color="#E2E8F0"),
                        rx.input(
                            name="pin_confirm_input",
                            type="password",
                            placeholder="Re-enter new PIN",
                            value=InventoryState.pin_confirm_input,
                            on_change=InventoryState.set_pin_confirm_input,
                            width="100%",
                        ),
                        spacing="1",
                        width="100%",
                    ),
                    rx.hstack(
                        rx.dialog.close(
                            rx.button(
                                "Cancel",
                                type="button",
                                variant="outline",
                                color_scheme="gray",
                                cursor="pointer",
                            ),
                        ),
                        rx.button(
                            rx.icon("check", size=15),
                            "Save PIN",
                            type="submit",
                            loading=InventoryState.is_saving_pin,
                            style={
                                "background": "linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%)",
                                "color": "white",
                                "fontWeight": "bold",
                                "cursor": "pointer",
                            },
                        ),
                        justify="end",
                        spacing="2",
                        width="100%",
                        padding_top="6px",
                    ),
                    spacing="3",
                    width="100%",
                ),
                on_submit=InventoryState.save_new_admin_pin,
                width="100%",
            ),
            max_width="400px",
            width="92vw",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=InventoryState.show_admin_pin_modal,
        on_open_change=InventoryState.set_show_admin_pin_modal,
    )


def empty_trash_confirmation_modal() -> rx.Component:
    """Confirmation dialog before permanently deleting all items & orders in Trash."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.vstack(
                rx.hstack(
                    rx.box(
                        rx.icon("trash-2", size=18, color="white"),
                        padding="8px",
                        border_radius="10px",
                        background="#EF4444",
                    ),
                    rx.dialog.title("Empty Trash?", margin="0", size="4", color="white"),
                    spacing="3",
                    align="center",
                ),
                rx.text(
                    f"Permanently delete {InventoryState.trashed_items_count} product(s) and {InventoryState.trashed_orders_count} order(s)? This cannot be undone.",
                    size="2",
                    color="#94A3B8",
                ),
                rx.hstack(
                    rx.dialog.close(
                        rx.button(
                            "Cancel",
                            variant="outline",
                            color_scheme="gray",
                            cursor="pointer",
                        ),
                    ),
                    rx.button(
                        rx.icon("trash-2", size=14),
                        "Empty Trash",
                        style={"background": "#EF4444", "color": "white", "cursor": "pointer"},
                        loading=InventoryState.is_emptying_trash,
                        on_click=InventoryState.execute_empty_trash,
                    ),
                    justify="end",
                    spacing="2",
                    width="100%",
                    padding_top="6px",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="400px",
            width="92vw",
            style={"background": "#151D2E", "border": "1px solid #2D3D5C"},
        ),
        open=InventoryState.show_empty_trash_modal,
        on_open_change=InventoryState.set_show_empty_trash_modal,
    )
