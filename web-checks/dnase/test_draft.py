"""Only type a harmless, unfinished UI note in disposable browser profiles."""

from playwright.sync_api import expect

from support import DNASE, button, check_layout, visit

NOTE = "Browser test note · تجربة"


# Isolate the shipped recovery UI from the data reader. The fixture only
# supplies a text field and the empty envelope required by the component.
DRAFT_HOST = """
import {mountRecovery} from './device-draft.js';
const field = document.querySelector('#labelInput');
const index = {sha256: '0'.repeat(64), records: [{length: 1}]};
// The storage UI validates its numeric controls against the host metadata.
for (const id of ['startInput', 'endInput']) document.getElementById(id).value = '1';
const recovery = mountRecovery({
    capture: () => ({
        index, items: [], example: true, current: 0, range: [1, 1], label: field.value
    }),
    restore: (file, entry) => {
        if (file || entry.hash !== index.sha256 || entry.notes.length) {
            throw Error('Expected only the unfinished test note');
        }
        field.value = entry.label;
        recovery.replaced(true);
    }
});
field.addEventListener('input', recovery.changed);
recovery.setBusy(false, true);
"""


def open_notes(page, *, saved=False):
    replacements = 0

    def host(route):
        nonlocal replacements
        if route.request.method == "GET" and route.request.resource_type == "script":
            replacements += 1
            route.fulfill(status=200, content_type="text/javascript", body=DRAFT_HOST)
        else:
            route.fallback()

    page.route(DNASE + "/app.js", host)
    visit(page, isolated_draft=True)
    assert replacements == 1, "Expected one local replacement of the entry script"
    panel = page.locator("#deviceDraft")
    # A stored draft is detected before the user opts in to restore it.
    state = panel.locator("#draftState")
    expect(state).to_have_attribute("role", "status")
    expect(state).to_have_text("Draft on device" if saved else "Session only")
    panel.locator("summary").click()
    expect(panel).to_contain_text("One unencrypted draft")
    message = panel.locator("#draftMessage")
    expect(message).to_have_attribute("role", "status")
    expect(message).to_contain_text("No automatic saving")
    field = page.get_by_role("textbox", name="Annotation label")
    expect(field).to_have_value("")
    check_layout(page)
    return field


def saved_text(page):
    # Inspect the shipped IndexedDB reader, independently of the fixture callback.
    return page.evaluate("""async () => {
        const {draftStore} = await import('./device-draft.js');
        const stored = await draftStore('read');
        if (!stored) return null;
        const {label, notes} = JSON.parse(stored.json);
        return {label, notes};
    }""")


def test_isolated_draft_component_skips_temporary_note(page):
    note = open_notes(page)
    note.fill(NOTE)
    expect(note).to_have_value(NOTE)
    assert saved_text(page) is None
    next_tab = page.context.new_page()
    open_notes(next_tab)
    button(next_tab, "Resume draft").click()
    expect(next_tab.locator("#draftMessage")).to_contain_text("no saved draft")
    expect(note).to_have_value(NOTE)


def save_component_note(page):
    note = open_notes(page)
    note.fill(NOTE)
    button(page, "Remember this draft").click()
    expect(page.locator("#draftMessage")).to_contain_text("Draft saved in this browser")
    expect(page.locator("#draftState")).to_have_text("This browser")
    assert saved_text(page) == {"label": NOTE, "notes": []}


def check_note_private(page):
    expect(page.locator("#draftState")).to_have_text("Draft on device")
    expect(page.locator("#labelInput")).to_have_value("")
    expect(page.locator("body")).not_to_contain_text(NOTE)


def test_example_outage_live_draft_prompt_and_cancel_with_component_seed(page):
    save_component_note(page)
    # Check the real entry point in a fresh tab. It must detect this draft
    # without revealing its content or discarding it during a failed startup.
    live = page.context.new_page()
    visit(live)
    check_note_private(live)
    live.locator("#deviceDraft summary").click()
    resume = button(live, "Resume draft")
    resume.click()
    expect(button(live, "Restore example draft")).to_be_visible()
    check_note_private(live)
    button(live, "Cancel restore").click()
    expect(live.locator("#draftMessage")).to_contain_text("Restore cancelled")
    expect(live.locator("#draftPicker")).to_be_hidden()
    expect(resume).to_be_focused()
    check_note_private(live)
    assert saved_text(live) == {"label": NOTE, "notes": []}


def test_isolated_draft_component_save_restore_and_remove(page):
    save_component_note(page)
    returning = page.context.new_page()
    restored = open_notes(returning, saved=True)
    button(returning, "Resume draft").click()
    restore = button(returning, "Restore example draft")
    expect(restore).to_be_visible()
    expect(restored).to_have_value("")
    button(returning, "Cancel restore").click()
    expect(returning.locator("#draftMessage")).to_contain_text("Restore cancelled")
    expect(restored).to_have_value("")
    button(returning, "Resume draft").click()
    restore.click()
    expect(returning.locator("#draftMessage")).to_contain_text("Draft restored")
    expect(restored).to_have_value(NOTE)
    expect(returning.locator("#draftState")).to_have_text("Draft on device")
    expect(button(returning, "Remember this draft")).to_be_enabled()
    expect(returning.locator("#draftMessage")).to_contain_text("This session is temporary")
    check_layout(returning)

    # Only confirm removal of the synthetic copy in this disposable guest profile.
    prompts = []

    def remove_our_note(dialog):
        prompts.append(dialog.type)
        if dialog.type == "confirm" and dialog.message.startswith("Remove the local draft"):
            dialog.accept()
        else:
            dialog.dismiss()

    returning.once("dialog", remove_our_note)
    button(returning, "Remove draft").click()
    expect(returning.locator("#draftMessage")).to_contain_text("draft was removed")
    assert prompts == ["confirm"]
    assert saved_text(returning) is None
    expect(restored).to_have_value(NOTE)
    fresh = page.context.new_page()
    open_notes(fresh)
    button(fresh, "Resume draft").click()
    expect(fresh.locator("#draftMessage")).to_contain_text("no saved draft")
