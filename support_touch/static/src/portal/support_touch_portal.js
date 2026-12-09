import { registry } from "@web/core/registry";
import { SupportTouch } from "@support_touch/touch_screen/touch_screen";

// The screen in the portal (customers): <owl-component name="support_touch.screen"/> of /my/soporte
registry.category("public_components").add("support_touch.screen", SupportTouch);
