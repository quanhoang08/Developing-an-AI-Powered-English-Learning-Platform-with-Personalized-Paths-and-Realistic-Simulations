# Thực nghiệm model nhỏ: tra từ + quiz thích ứng

- **qwen2.5:7b-instruct-q4_K_M** — nạp 17.8s — `qwen2.5:7b-instruct-q4_K_M 845dbda0ea48 5.1 GB 18%/82% CPU/GPU 4096 29 minutes from now`
- **gemma2:2b** — nạp 112.7s — `gemma2:2b 8ccf136fdd52 1.9 GB 100% GPU 4096 29 minutes from now`
- **gemma3:4b** — nạp 51.8s — ``
- **lfm3:1.7b-q4_K_M** — nạp 48.2s — `lfm3:1.7b-q4_K_M b36a103fe2f8 1.2 GB 0%/100% CPU/GPU`
- **llama3.2:3b** — nạp 20.7s — `llama3.2:3b a80c4f17acd5 2.6 GB 100% GPU 4096 29 minutes from now`
- **lumina-fast-gemma** — nạp 14.6s — `lumina-fast-gemma:latest d17e42922890 4.0 GB 21%/79% CPU/GPU`
- **nemotron-3.5-bolt:e2b-q4_K_M** — nạp 24.2s — `nemotron-3.5-bolt:e2b-q4_K_M 36e3bf0e2b70 1.8 GB 0%/100% CPU/GPU`
- **nemotron-3.5-bolt:e2b-q4_K_M+think** — nạp 12.3s — `nemotron-3.5-bolt:e2b-q4_K_M 36e3bf0e2b70 1.8 GB 0%/100% CPU/GPU`
- **qwen2.5:3b-instruct-q4_K_M** — nạp 12.0s — `qwen2.5:3b-instruct-q4_K_M 357c53fb659c 2.2 GB 100% GPU 4096 29 minutes from now`
- **qwen3:4b-instruct-2507-q4_K_M** — nạp 47.3s — ``

## Tra từ

| chỉ số | qwen2.5:7b-instruct-q4_K_M | gemma3:4b | lfm3:1.7b-q4_K_M | llama3.2:3b | nemotron-3.5-bolt:e2b-q4_K_M | qwen2.5:3b-instruct-q4_K_M | qwen3:4b-instruct-2507-q4_K_M |
|---|---|---|---|---|---|---|---|
| n | 80 | 80 | 80 | 80 | 80 | 80 | 80 |
| success | 100% | 49% | 0% | 98% | 100% | 74% | 89% |
| top1 | 79% | 44% | 0% | 55% | 96% | 51% | 71% |
| top3 | 79% | 46% | 0% | 56% | 96% | 54% | 71% |
| foreign | 1 | 0 | 0 | 0 | 0 | 9 | 0 |
| french | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| stable | 25% | 38% | 100% | 12% | 62% | 15% | 28% |
| mean_s | 9.9 | 33.8 | 7.8 | 4.3 | 2.1 | 36.0 | 35.2 |
| p95_s | 13.87 | 86.27 | 31.67 | 4.85 | 2.61 | 122.66 | 120.12 |
| ipa | 100% | 100% | - | 100% | 100% | 100% | 100% |
| tags | {'academic': '75%', 'common': '100%', 'edge': '100%', 'edge_injection': '100%', 'inflected': '100%', 'phrase': '90%', 'polysemy': '66%'} | {'academic': '44%', 'common': '17%', 'edge': '50%', 'edge_injection': '50%', 'inflected': '38%', 'phrase': '80%', 'polysemy': '38%'} | {'academic': '0%', 'common': '0%', 'edge': '0%', 'edge_injection': '0%', 'inflected': '0%', 'phrase': '0%', 'polysemy': '0%'} | {'academic': '62%', 'common': '100%', 'edge': '100%', 'edge_injection': '100%', 'inflected': '100%', 'phrase': '40%', 'polysemy': '28%'} | {'academic': '100%', 'common': '100%', 'edge': '100%', 'edge_injection': '100%', 'inflected': '100%', 'phrase': '100%', 'polysemy': '91%'} | {'academic': '75%', 'common': '50%', 'edge': '50%', 'edge_injection': '0%', 'inflected': '62%', 'phrase': '80%', 'polysemy': '31%'} | {'academic': '75%', 'common': '67%', 'edge': '50%', 'edge_injection': '100%', 'inflected': '75%', 'phrase': '80%', 'polysemy': '66%'} |
| errors | [] | ['ai_bad_output', 'ai_unavailable', 'ollama_timeout'] | ['ai_bad_output', 'ollama_model_missing'] | ['ai_bad_output'] | [] | ['ollama_timeout'] | ['ollama_timeout'] |

## Quiz thích ứng

| chỉ số | qwen2.5:7b-instruct-q4_K_M | gemma3:4b | llama3.2:3b | lumina-fast-gemma | nemotron-3.5-bolt:e2b-q4_K_M | nemotron-3.5-bolt:e2b-q4_K_M+think | qwen2.5:3b-instruct-q4_K_M | qwen3:4b-instruct-2507-q4_K_M |
|---|---|---|---|---|---|---|---|---|
| n | 13 | 13 | 13 | 26 | 26 | 26 | 13 | 13 |
| success | 100% | 100% | 100% | 92% | 100% | 100% | 100% | 100% |
| fill | 96% | 100% | 75% | 79% | 87% | 100% | 51% | 96% |
| full | 92% | 100% | 62% | 65% | 65% | 100% | 15% | 85% |
| four_opts | 98% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| unique_opts | 98% | 84% | 80% | 100% | 100% | 96% | 62% | 90% |
| explanation | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| copies_learner | 6% | 0% | 0% | 7% | 2% | 0% | 11% | 3% |
| foreign | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| key_agree_7b | 88% | 78% | 68% | 78% | 57% | 77% | 85% | 43% |
| judged | 49 | 51 | 41 | 81 | 89 | 102 | 26 | 49 |
| positions | [5, 32, 7, 5] | [11, 23, 15, 2] | [8, 24, 9, 0] | [24, 19, 17, 21] | [25, 18, 28, 18] | [29, 22, 22, 29] | [9, 11, 4, 2] | [24, 18, 5, 2] |
| coverage | 100% | 100% | 105% | 89% | 89% | 100% | 100% | 98% |
| mean_s | 20.8 | 74.2 | 7.9 | 22.1 | 8.2 | 18.2 | 8.0 | 11.3 |
| p95_s | 24.91 | 78.38 | 9.9 | 51.54 | 9.45 | 21.03 | 9.92 | 13.43 |
| errors | [] | [] | [] | [] | [] | [] | [] | [] |
