# Real model test

Tested on December 5, 2026 with Qwen2.5 1.5B Instruct Q4_K_M served by llama.cpp over a loopback OpenAI-compatible endpoint. The app called that provider, not a stub, for the following checks.

- **Refund policy:** the model generated the documented 5-business-day issuance window.
- **Follow-up:** without restating the original question, the model used the 2–5-business-day bank posting window.
- **Custom knowledge:** after importing a fictional warranty note, the model answered that the Lynx strap had a 17-month manufacturing-defect warranty.
- **Session behavior:** each reply streamed multiple deltas. A fresh cookie did not see another browser's history or imported document. Reset removed chat history and removing the imported document removed it from the document list.

The small model did not emit inline source markers on these three generations. The UI showed passages separately as **retrieved sources**, not as citations explicitly chosen by the model. This smoke run does not establish accuracy on other policy questions.

Run against a locally configured app and real provider: `python3 scripts/smoke_real_model.py`. The script uses a new anonymous session and adds, then removes, a fictional sample document.
