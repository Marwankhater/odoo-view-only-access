import { session } from "@web/session";

// What sits outside the views is left out by view_only.scss.
if (session.view_only_access) {
    document.documentElement.classList.add("o_view_only");
}
