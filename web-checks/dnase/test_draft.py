"""Only type a harmless, unfinished UI note in disposable browser profiles."""

from playwright.sync_api import expect

from support import button, check_layout, visit

NOTE = "Browser test note · تجربة"


def open_notes(page, *, saved=False):
    visit(page)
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


def test_temporary_note_is_not_recovered(page):
    note = open_notes(page)
    note.fill(NOTE)
    expect(note).to_have_value(NOTE)
    next_tab = page.context.new_page()
    open_notes(next_tab)
    button(next_tab, "Resume draft").click()
    expect(next_tab.locator("#draftMessage")).to_contain_text("no saved draft")
    expect(note).to_have_value(NOTE)


def test_draft_requires_explicit_save_and_restore(page):
    note = open_notes(page)
    note.fill(NOTE)
    button(page, "Remember this draft").click()
    expect(page.locator("#draftMessage")).to_contain_text("Draft saved in this browser")
    expect(page.locator("#draftState")).to_have_text("This browser")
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
    expect(restored).to_have_value(NOTE)
    fresh = page.context.new_page()
    open_notes(fresh)
    button(fresh, "Resume draft").click()
    expect(fresh.locator("#draftMessage")).to_contain_text("no saved draft")
