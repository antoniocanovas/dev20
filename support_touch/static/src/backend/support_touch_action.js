import { registry } from "@web/core/registry";
import { SupportTouch } from "@support_touch/touch_screen/touch_screen";

// The screen in the backend (consultants), as the client action of the menu
registry.category("actions").add("support_touch.screen", SupportTouch);
