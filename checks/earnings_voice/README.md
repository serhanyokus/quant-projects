# Does a tense executive voice predict the stock?

A popular project idea says a CEO's voice gives the next move away. I tested it on real recordings. In this sample it does not.

| Test, 27 US-listed companies | Rank correlation | p-value |
| --- | --- | --- |
| Voice stress and the next 20 trading days (main test) | -0.07 | 0.72 |
| Voice stress and the next 5 trading days | -0.14 | 0.49 |
| Voice stress and the reaction day | -0.23 | 0.26 |

Returns are measured above SPY. None of the 15 correlations tested is significant, even before correcting for the number of tests.

## Method

1. **Calls:** 44 full recordings from 2020 to early 2021 in the [Earnings-21](https://huggingface.co/datasets/Revai/earnings21) set (Revai, CC BY-SA 4.0).
2. **Timing:** the transcripts name the speakers but have no times. Whisper tiny recognises a 15-second clip every 150 seconds, and each clip is matched to the transcript. Halfway between two clips the timing is off by a median of 3.2 seconds (35 checks on four calls).
3. **Speaker:** the executive who says the most in the Q&A and also spoke in the prepared remarks.
4. **Stress:** the average of four changes from prepared remarks to Q&A: pitch, pitch spread, share of pauses and filler words. Each person is compared with themselves, so microphones and natural voices cancel out.
5. **Returns:** report dates were checked against SEC filing times. The 20-day return starts at the close of the reaction day.

The stress formula and the main test were written before any return was looked at.

## Limits

- 27 companies is a small sample. It could only detect a correlation of about 0.52 or stronger, so a weak effect is not ruled out.
- 43 of 44 calls gave voice measures. The rest dropped out because the company has no US listing, no reliable date or no price history on Yahoo Finance. Companies that were later taken over or failed are therefore missing.
- Timing errors mix a little of the analyst's voice into short answers.
- All calls fall in the pandemic year. Stress is measured from sound, not from what the person felt.

## Run

```
pip install praat-parselmouth faster-whisper rapidfuzz soundfile yfinance scipy pandas
python voice.py work          # downloads about 4.5 GB, one call at a time
python test.py work/voice.jsonl
```

`calls.csv` holds the measures and returns, `result.json` every test. Not investment advice.
