# Acceptance criteria (starting draft - Jira SCRUM-42)

Format: Given / When / Then. Each item names the automated test that covers it, if there is one.

| Story | Criteria | Test |
|---|---|---|
| US-02 | Given a new email, when I register with a password of 8+ characters, then I am signed in. A repeated email is refused (409). Wrong password gives 401. | `test_register_login_me`, `test_duplicate_email_and_no_token` |
| US-03 | Given a service in the database, when I ask about it, then the answer lists its documents and says where to get each one. If nothing matches, the AI says it could not find it. | `test_fallback_answer_uses_database`, `test_unknown_question_is_honest` |
| US-05 | Given a Sinhala or Tamil question, when a translator is available, then the whole answer comes back in that language only. | manual (needs LibreTranslate/Ollama) |
| US-06 | Given a stored document, when it appears in an answer, then a download link is shown and the file downloads. Unpublished documents cannot be downloaded. | `test_import_discover_download`, `test_upload_document_and_unpublish` |
| US-07/08 | Given a chat about a service, when I press Create Checklist, then items are created; Done is refused until all items are ticked (400); after Done the checklist is under "Done" and can be moved back. | `test_checklist_flow` |
| US-09 | Given a checklist from a chat, when I press Ask More, then the same conversation opens with its full history. | manual (UI) |
| US-11 | Given my chats, when another user asks for them, then they are not found (404). | `test_history_rename_delete_are_per_user`, `test_checklists_are_private` |
| US-12 | Given a posted question, when an admin answers it, then the answer shows on the Q&A page; hidden questions do not show. | `test_qa_flow` |
| US-14 | Given a daily limit of 1, when I send a second message, then I get 429; with no credits left I get 402. | `test_daily_limit_and_credits` |
| US-15/16 | Given an admin, when they add a service, requirement, form guide or document, then it is available to the chat. Downloads from websites outside the allowed list are refused. | `test_admin_knowledge_crud`, `test_blocked_websites` |
| US-17/18 | Given an admin, when they block a user, then that user's requests are refused (403). Admins cannot block themselves. | `test_blocked_user_is_refused`, `test_admin_cannot_block_self`, `test_plans_crud` |
| US-19 | Given a locked feature, when anyone uses it, then they get 403 `feature_locked`. | `test_feature_lock`, `test_registration_can_be_locked` |
| All | Pages work on a 390 px wide phone without sideways scrolling. | manual (browser) |
