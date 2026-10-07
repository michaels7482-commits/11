# Universal Model Exchange — V101

`danidin.exchange.ModelProvider` defines discovery, health, capabilities, cost estimates, generation, streaming and request cancellation. Normalized outcomes distinguish unavailable configuration, authentication, rate limiting, timeout, redirect/network rejection and invalid responses. Usage normalization belongs to the same adapter boundary. The catalog records protocol families and endpoint policy; it does not fabricate current model IDs.

| Provider family | Wire adapter | Credential environment name | Default release status |
|---|---|---|---|
| Ollama | Ollama local | None | Local endpoint adapter; actual installed models discovered |
| LM Studio / generic local endpoint | OpenAI-compatible local | None | Local endpoint required |
| llama.cpp compatible server | OpenAI-compatible local | None | Local endpoint required |
| OpenAI | OpenAI-compatible | `OPENAI_API_KEY` | UNCONFIGURED |
| Anthropic | Anthropic | `ANTHROPIC_API_KEY` | UNCONFIGURED |
| Google Gemini | Gemini | `GEMINI_API_KEY` | UNCONFIGURED |
| xAI / Grok | OpenAI-compatible | `XAI_API_KEY` | UNCONFIGURED |
| DeepSeek | OpenAI-compatible | `DEEPSEEK_API_KEY` | UNCONFIGURED |
| Alibaba / Qwen | OpenAI-compatible | `DASHSCOPE_API_KEY` | UNCONFIGURED |
| Moonshot / Kimi | OpenAI-compatible | `MOONSHOT_API_KEY` | UNCONFIGURED |
| Zhipu / GLM | OpenAI-compatible | `ZHIPU_API_KEY` | UNCONFIGURED |
| MiniMax | OpenAI-compatible | `MINIMAX_API_KEY` | UNCONFIGURED |
| Mistral | OpenAI-compatible | `MISTRAL_API_KEY` | UNCONFIGURED |
| OpenRouter | OpenAI-compatible | `OPENROUTER_API_KEY` | UNCONFIGURED |
| Hugging Face inference | OpenAI-compatible router | `HF_TOKEN` | UNCONFIGURED |
| Generic authorized cloud endpoint | OpenAI-compatible | `DANI_GENERIC_API_KEY` | UNCONFIGURED; explicit endpoint/host allowlist needed |

Shared-protocol support means actual request/response/stream handling exists. It is not a claim that every vendor endpoint, model modality or live account has been tested. A family can change its API, pricing or model IDs. Discovery is used when supported; otherwise explicit model definitions, capabilities and prices are owner-supplied data. The UI handles model lists and availability separately from configured catalog names.

The universal generation interface currently accepts text/system prompts. `VISION` filters models declared vision-capable in metadata; it is not an implemented image-upload/payload API or verified image inference. No full multimodal support is claimed. A 429 response can persist a Retry-After cooldown, which health probes do not bypass.

No model weights are bundled or silently downloaded. The legacy local defaults `qwen2.5:3b`, `llama3.2:3b`, `gemma2:2b` and optional `nomic-embed-text` are configurable suggestions, not evidence of availability. Install Ollama from [its official download page](https://ollama.com/download) if desired, select models under their licenses, then use discovery/health. For LM Studio or llama.cpp select the actual running loopback endpoint; do not assume a particular port or infer a valid model ID from a filename.

Local URLs may use loopback under the LOCAL_PROVIDER boundary. Optional cloud endpoints must use approved public HTTPS hostnames, pass DNS/redirect policy and use explicitly configured credentials. Keys are stored by environment name in provider records, not by raw credential value. A key alone does not enable paid calls: provider enablement, model pricing/selection and budget policy must also permit them.

Exchange cloud adapters read the named process-environment credential. The separate DPAPI/protected-file secret abstraction is not automatically used as the exchange's credential source in this release; placing a key only in that store does not configure a live cloud adapter. Service setup must deliberately supply any optional credential to the process without publishing it in the repository.

Streaming emits bounded normalized events. Cancel interrupts local request handling; it cannot promise that a remote vendor has stopped billing. A cloud call with uncertain charge retains conservative budget exposure. Free quotas are legitimate explicitly configured offers, not bypassed subscriptions, promotional trials or automatically purchased credits.

Cloud health/discovery is not probed automatically just because a family appears in the catalog. Configured remote requests use exact HTTPS host allowlists, checked public DNS and pinned IP/TLS SNI; redirects and environment proxies are not silently followed. A free-quota declaration must supply its expiry and token bound. If a supposed free call reports a nonzero charge, the ledger records paid usage and disables that provider instead of relabeling paid tokens as free.

The six-role council uses Planner, Researcher, Coder, Critic, Verifier and Judge. It stores concise verdicts (`ADOPT`, `IMPROVE`, `OUTBUILD`, `WATCH`, `REJECT`), provider/model identities, evidence references, partial failures and usage. It does not store hidden chain-of-thought or represent role agreement as an executed factual verification.
