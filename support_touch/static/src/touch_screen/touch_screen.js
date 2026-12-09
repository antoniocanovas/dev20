import { Component, markup, onPatched, onWillStart, onWillUnmount, proxy, useListener, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { isDisplayStandalone } from "@web/core/browser/feature_detection";
import { _t } from "@web/core/l10n/translation";
import { deserializeDateTime, formatDateTime } from "@web/core/l10n/dates";
import { useService } from "@web/core/utils/hooks";

export const MODEL = "support.touch";
// The topic chosen, kept on this device
const TOPIC_KEY = "support_touch.topic";

// Sections with "In progress" and "Archived" (as PROGRESS_SECTIONS of support.touch)
const PROGRESS_SECTIONS = ["chats", "cards", "exams", "videos", "podcasts"];
// Seconds of play between two saves of the position of a video or an audio
const POSITION_SAVE_EVERY = 10;
// A position closer than this to the start or the end is not resumed
const POSITION_MARGIN = 5;

/**
 * The embedded player of a YouTube or Vimeo link, starting at `start` seconds, with the API
 * that tells the time played (by postMessage), or false.
 */
export function embedUrl(url, start = 0) {
    if (!url) {
        return false;
    }
    const seconds = Math.floor(start || 0);
    let match = url.match(/(?:youtube\.com\/(?:watch\?(?:.*&)?v=|embed\/|shorts\/)|youtu\.be\/)([\w-]{6,})/);
    if (match) {
        const origin = encodeURIComponent(browser.location.origin);
        return `https://www.youtube-nocookie.com/embed/${match[1]}?enablejsapi=1&origin=${origin}${seconds ? `&start=${seconds}` : ""}`;
    }
    match = url.match(/vimeo\.com\/(?:video\/)?(\d+)/);
    if (match) {
        return `https://player.vimeo.com/video/${match[1]}?api=1${seconds ? `#t=${seconds}s` : ""}`;
    }
    return false;
}

/** "m:ss" or "h:mm:ss" of some seconds. */
export function formatPosition(seconds) {
    const total = Math.floor(seconds || 0);
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = String(total % 60).padStart(2, "0");
    return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

/**
 * Self-training portal for the customers, made for touch screens (phone, tablet, PC).
 *
 * The home shows one big tile per section (chat, self-assessment, exam, video tutorials,
 * podcast and tickets) and the elements opened lately. A filter by topic, on every screen,
 * narrows the content of the sections. All the data comes from the model support.touch.
 *
 * The same component runs in the portal (/my/soporte, the customers, with the prop `portal`)
 * and in the backend (the consultants, as a client action): it only uses the services of both.
 */
export class SupportTouch extends Component {
    static template = "support_touch.TouchScreen";
    // The props of a client action in the backend, or { portal: true } in the portal
    props = useProps();

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.isPortal = Boolean(this.props.portal);
        // Backend only: the app can be installed, and the home menu of Odoo Enterprise
        this.pwa = "pwa" in this.env.services ? useService("pwa") : null;
        this.homeMenu = "home_menu" in this.env.services ? useService("home_menu") : null;
        this.sections = [
            { key: "chats", name: _t("Chat"), icon: "forum", help: _t("Ask how to do something in Odoo") },
            { key: "cards", name: _t("Self-assessment"), icon: "lightbulb", help: _t("Questions with their solution") },
            { key: "exams", name: _t("Exam"), icon: "school", help: _t("Test yourself and get a grade") },
            { key: "videos", name: _t("Video tutorials"), icon: "play_circle", help: _t("Short videos, step by step") },
            { key: "podcasts", name: _t("Podcast"), icon: "podcasts", help: _t("Listen while you work") },
            { key: "tickets", name: _t("Tickets"), icon: "confirmation_number", help: _t("Ask your consultant for help") },
        ];
        this.state = proxy({
            data: null,
            // false (home) or the key of a section
            section: false,
            topicId: this.getSavedTopic(),
            items: [],
            // The elements opened lately: all of them at home, of the section in a section
            recent: [],
            loading: false,
            sending: false,
            // The ones in progress or the ones archived by the user (see support.progress)
            archived: false,
            // The element opened (see open_item of support.touch)
            detail: null,
            // Card: the answer shown
            showAnswer: false,
            // Exam: the options chosen by question, then the grade
            answers: {},
            result: null,
            // Chat and ticket: the message being written
            message: "",
            // Ticket being written: { name, description }
            ticket: null,
        });
        this.scrollChat = false;
        // The video or audio playing: its element (or the embedded player) and the last
        // position saved, so that it's saved every POSITION_SAVE_EVERY seconds and when leaving
        this.media = null;
        onWillUnmount(() => this.savePosition());
        // Players of YouTube and Vimeo: they tell the time played by messages
        useListener(window, "message", (ev) => this.onPlayerMessage(ev));
        onPatched(() => {
            if (this.scrollChat) {
                this.scrollChat = false;
                const messages = document.querySelector(".o_support_touch_messages");
                if (messages) {
                    messages.scrollTop = messages.scrollHeight;
                }
            }
        });
        onWillStart(async () => {
            this.state.data = await this.orm.call(MODEL, "get_screen_data", []);
            this.state.recent = this.state.data.recent;
            if (this.state.topicId && !this.state.data.topics.some((t) => t.id === this.state.topicId)) {
                this.state.topicId = false;
            }
        });
        useListener(window, "keydown", (ev) => {
            if (ev.key === "Escape" && this.state.section && !document.querySelector(".modal")) {
                ev.preventDefault();
                this.onBack();
            }
        });
    }

    // ------------------------------------------------------------------
    // Navigation
    // ------------------------------------------------------------------

    get currentSection() {
        return this.sections.find((section) => section.key === this.state.section);
    }

    sectionOf(key) {
        return this.sections.find((section) => section.key === key);
    }

    getSavedTopic() {
        try {
            return parseInt(browser.localStorage.getItem(TOPIC_KEY)) || false;
        } catch {
            return false;
        }
    }

    async onTopic(topicId) {
        this.state.topicId = topicId;
        try {
            browser.localStorage.setItem(TOPIC_KEY, topicId || "");
        } catch {
            // Without storage the topic is not kept
        }
        if (this.state.section && !this.state.detail) {
            await this.loadItems();
        }
    }

    async openSection(key) {
        this.resetDetail();
        this.state.ticket = null;
        this.state.archived = false;
        this.state.section = key;
        this.state.items = [];
        await Promise.all([this.loadItems(), this.loadRecent()]);
    }

    async loadItems() {
        this.state.loading = true;
        try {
            this.state.items = await this.orm.call(MODEL, "get_items", [
                this.state.section,
                this.state.topicId,
                this.hasProgress && this.state.archived,
            ]);
        } finally {
            this.state.loading = false;
        }
    }

    async loadRecent() {
        this.state.recent = await this.orm.call(MODEL, "get_recent", [this.state.section || false]);
    }

    get hasProgress() {
        return PROGRESS_SECTIONS.includes(this.state.section);
    }

    async onListFilter(archived) {
        if (this.state.archived !== archived) {
            this.state.archived = archived;
            await this.loadItems();
        }
    }

    resetDetail() {
        this.savePosition();
        this.media = null;
        this.state.detail = null;
        this.state.showAnswer = false;
        this.state.answers = {};
        this.state.result = null;
        this.state.message = "";
    }

    async onBack() {
        if (this.state.sending) {
            return;
        }
        if (this.state.detail || this.state.ticket) {
            this.resetDetail();
            this.state.ticket = null;
            await Promise.all([this.loadItems(), this.loadRecent()]);
        } else {
            this.state.section = false;
            this.state.items = [];
            await this.loadRecent();
        }
    }

    async openItem(section, id) {
        if (this.state.section !== section) {
            this.state.section = section;
            this.state.items = [];
        }
        this.resetDetail();
        this.state.ticket = null;
        this.state.detail = await this.orm.call(MODEL, "open_item", [section, id]);
        this.scrollChat = section === "chats";
    }

    onRecent(recent) {
        return this.openItem(recent.section, recent.res_id);
    }

    onOdooHome() {
        if (this.isPortal) {
            browser.location.href = "/my";
        } else if (this.homeMenu) {
            this.homeMenu.toggle(true);
        } else {
            browser.location.href = "/odoo";
        }
    }

    canInstall() {
        return Boolean(this.pwa?.isAvailable) && !isDisplayStandalone();
    }

    onInstall() {
        this.pwa.show();
    }

    // ------------------------------------------------------------------
    // Formats
    // ------------------------------------------------------------------

    formatDate(value) {
        return value ? formatDateTime(deserializeDateTime(value)) : "";
    }

    formatScore(value) {
        return `${Math.round(value * 10) / 10} %`;
    }

    html(value) {
        // Sanitized by the Html fields of the server
        return markup(value || "");
    }

    stateName(state) {
        return state === "validated" ? _t("Published") : _t("Draft");
    }

    ticketClass(state) {
        return { new: "text-bg-info", in_progress: "text-bg-warning", closed: "text-bg-success" }[state] || "text-bg-secondary";
    }

    examSummary(item) {
        if (!item.attempt_count) {
            return _t("%(count)s questions", { count: item.question_count });
        }
        return _t("%(count)s questions · last %(last)s · best %(best)s", {
            count: item.question_count,
            last: this.formatScore(item.last_score),
            best: this.formatScore(item.best_score),
        });
    }

    consultantText(item) {
        return _t("Consultant: %(name)s", { name: item.consultant });
    }

    get resultText() {
        const result = this.state.result;
        return _t("%(right)s of %(total)s questions right", { right: result.right_count, total: result.question_count });
    }

    get submitText() {
        return _t("Correct (%(answered)s/%(total)s)", {
            answered: this.answeredCount,
            total: this.state.detail.questions.length,
        });
    }

    embedUrl(detail) {
        return embedUrl(detail.url, this.resumeAt(detail));
    }

    formatPosition(seconds) {
        return formatPosition(seconds);
    }

    // ------------------------------------------------------------------
    // Archive (by user)
    // ------------------------------------------------------------------

    async onToggleArchived(ev) {
        const detail = this.state.detail;
        const archived = ev.target.checked;
        await this.run(async () => {
            detail.archived = await this.orm.call(MODEL, "set_archived", [detail.section, detail.id, archived]);
        });
        ev.target.checked = detail.archived;
        this.notification.add(
            detail.archived
                ? _t("Archived: it won't be offered again. Find it in Archived.")
                : _t("Back in progress."),
            { type: "info" }
        );
    }

    // ------------------------------------------------------------------
    // Videos and podcasts: go on where the user stopped
    // ------------------------------------------------------------------

    /** The second to resume a video or an audio at, or 0 (near the start or the end). */
    resumeAt(detail) {
        const { position, duration } = detail;
        if (!position || position < POSITION_MARGIN || (duration && position > duration - POSITION_MARGIN)) {
            return 0;
        }
        return position;
    }

    resumeText(item) {
        return _t("Go on at %(position)s", { position: formatPosition(item.position) });
    }

    startMedia(detail, getTime) {
        this.media = { section: detail.section, id: detail.id, getTime, saved: detail.position || 0, last: null };
    }

    /** A <video> or <audio> ready: start where the user stopped. */
    onMediaLoaded(ev) {
        const detail = this.state.detail;
        const element = ev.target;
        const start = this.resumeAt(detail);
        if (start) {
            element.currentTime = start;
        }
        this.startMedia(detail, () => ({ position: element.currentTime, duration: element.duration || 0 }));
    }

    onMediaTime() {
        const media = this.media;
        if (media) {
            const { position } = media.getTime();
            if (Math.abs(position - media.saved) >= POSITION_SAVE_EVERY) {
                this.savePosition();
            }
        }
    }

    onMediaPause() {
        this.savePosition();
    }

    onMediaEnded() {
        // Watched to the end: the next time it starts again
        this.savePosition(0);
    }

    /** An embedded player loaded: ask it for the time played. */
    onEmbedLoad(ev) {
        const frame = ev.target;
        const detail = this.state.detail;
        const player = { position: this.resumeAt(detail), duration: detail.duration || 0 };
        this.startMedia(detail, () => ({ ...player }));
        this.media.player = player;
        this.media.frame = frame;
        if (frame.src.includes("youtube")) {
            frame.contentWindow?.postMessage(JSON.stringify({ event: "listening", id: 1, channel: "widget" }), "*");
        } else if (frame.src.includes("vimeo")) {
            frame.contentWindow?.postMessage(JSON.stringify({ method: "addEventListener", value: "timeupdate" }), "*");
        }
    }

    onPlayerMessage(ev) {
        const media = this.media;
        if (!media?.frame || ev.source !== media.frame.contentWindow) {
            return;
        }
        let data = ev.data;
        if (typeof data === "string") {
            try {
                data = JSON.parse(data);
            } catch {
                return;
            }
        }
        if (data?.event === "infoDelivery" && data.info) {
            // YouTube
            if (typeof data.info.currentTime === "number") {
                media.player.position = data.info.currentTime;
            }
            if (typeof data.info.duration === "number") {
                media.player.duration = data.info.duration;
            }
            if (data.info.playerState === 0) {
                this.savePosition(0);
                return;
            }
        } else if (data?.event === "timeupdate" && data.data) {
            // Vimeo
            media.player.position = data.data.seconds;
            media.player.duration = data.data.duration;
        } else {
            return;
        }
        this.onMediaTime();
    }

    /** Save where the user is (or `position`), if it changed. */
    savePosition(position) {
        const media = this.media;
        if (!media) {
            return;
        }
        const time = media.getTime();
        const value = position ?? time.position;
        if (!Number.isFinite(value) || (position === undefined && Math.abs(value - media.saved) < 1)) {
            return;
        }
        media.saved = value;
        if (this.state.detail?.id === media.id) {
            this.state.detail.position = value;
        }
        this.orm.silent
            .call(MODEL, "save_position", [media.section, media.id, value, Number.isFinite(time.duration) ? time.duration : 0])
            .catch(() => {});
    }

    // ------------------------------------------------------------------
    // Publication (consultants)
    // ------------------------------------------------------------------

    async onSetState(state) {
        const detail = this.state.detail;
        await this.run(async () => {
            detail.state = await this.orm.call(MODEL, "set_state", [detail.section, detail.id, state]);
        });
    }

    onShowAnswer() {
        this.state.showAnswer = true;
    }

    // ------------------------------------------------------------------
    // Exam
    // ------------------------------------------------------------------

    isChosen(question, option) {
        return (this.state.answers[question.id] || []).includes(option.id);
    }

    onChoose(question, option) {
        if (this.state.result) {
            return;
        }
        const chosen = this.state.answers[question.id] || [];
        if (question.multiple) {
            this.state.answers[question.id] = chosen.includes(option.id)
                ? chosen.filter((id) => id !== option.id)
                : [...chosen, option.id];
        } else {
            this.state.answers[question.id] = [option.id];
        }
    }

    get answeredCount() {
        return Object.values(this.state.answers).filter((ids) => ids.length).length;
    }

    questionResult(question) {
        return this.state.result?.questions.find((q) => q.id === question.id);
    }

    optionClass(question, option) {
        const result = this.questionResult(question);
        if (!result) {
            return this.isChosen(question, option) ? "btn-primary" : "btn-outline-secondary";
        }
        if (result.option_ids.includes(option.id)) {
            return "btn-success";
        }
        return this.isChosen(question, option) ? "btn-danger" : "btn-outline-secondary";
    }

    async onSubmitExam() {
        const optionIds = Object.values(this.state.answers).flat();
        await this.run(async () => {
            this.state.result = await this.orm.call(MODEL, "submit_exam", [this.state.detail.id, optionIds]);
        });
        document.querySelector(".o_support_touch_body")?.scrollTo({ top: 0 });
    }

    onRetryExam() {
        this.state.answers = {};
        this.state.result = null;
    }

    // ------------------------------------------------------------------
    // Chat
    // ------------------------------------------------------------------

    onNewChat() {
        this.resetDetail();
        this.state.detail = { id: false, section: "chats", name: _t("New conversation"), messages: [] };
    }

    onMessageInput(ev) {
        this.state.message = ev.target.value;
    }

    onMessageKeydown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.onSendMessage();
        }
    }

    async onSendMessage() {
        const body = this.state.message.trim();
        if (!body || this.state.sending) {
            return;
        }
        const detail = this.state.detail;
        await this.run(async () => {
            const chat = await this.orm.call(MODEL, "post_chat_message", [detail.id, body, this.state.topicId]);
            Object.assign(detail, chat);
            this.state.message = "";
            this.scrollChat = true;
        });
    }

    // ------------------------------------------------------------------
    // Tickets
    // ------------------------------------------------------------------

    onNewTicket() {
        this.resetDetail();
        this.state.ticket = { name: "", description: "" };
    }

    onTicketInput(field, ev) {
        this.state.ticket[field] = ev.target.value;
    }

    async onCreateTicket() {
        const ticket = this.state.ticket;
        if (!ticket.name.trim()) {
            this.notification.add(_t("Write the subject of the ticket."), { type: "warning" });
            return;
        }
        await this.run(async () => {
            await this.orm.call(MODEL, "create_ticket", [ticket.name, ticket.description, this.state.topicId]);
            this.notification.add(_t("Ticket sent. Your consultant will answer you."), { type: "success" });
            this.state.ticket = null;
            await this.loadItems();
        });
    }

    async onSendTicketMessage() {
        const body = this.state.message.trim();
        if (!body || this.state.sending) {
            return;
        }
        const detail = this.state.detail;
        await this.run(async () => {
            detail.comments = await this.orm.call(MODEL, "post_ticket_message", [detail.id, body]);
            this.state.message = "";
        });
    }

    // ------------------------------------------------------------------

    /** Run a call to the server once at a time. */
    async run(callback) {
        if (this.state.sending) {
            return;
        }
        this.state.sending = true;
        try {
            await callback();
        } finally {
            this.state.sending = false;
        }
    }
}
