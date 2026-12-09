# AI prompt record

Tool used in this session: ChatGPT / Codex.

## Exact task request

> [@GitHub](plugin://github@openai-curated-remote?remotePluginId=plugin_connector_1p_1a69035c238881919c4190932b2df699) [https://github.com/Adeno2003/Legacy-Modernization-Strangler-Fig-Prototype-Migration-Strategy](https://github.com/Adeno2003/Legacy-Modernization-Strangler-Fig-Prototype-Migration-Strategy) do this assignment

The follow-up supplied the full Week 10 assignment brief as an attachment. That attachment was the rest of the input. The sample architect prompt embedded in the assignment was provided as part of the attachment, with no separate submission to a second AI tool.

## Initial design and review

The first-pass design split traffic between a legacy users/orders backend and an independent modern inventory backend. It established a shared gateway and kept both services running. A split alone does not prove that existing clients can cut over without a URL change. A copied inventory fixture also does not establish how a production stock count stays current.

The implementation added legacy inventory on the same public path, a runtime route switch, an explicit rollback, a two-second upstream timeout, and a JSON 502 response. The migration plan added log-based data synchronization, single-writer ownership, validation gates, and a rollback boundary for post-cutover writes. The README identifies which QA checks ran locally and which are assigned to CI or the recording.
