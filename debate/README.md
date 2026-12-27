# Bull vs bear, with a referee

Five roles (bull, bear, macro, risk, referee) argue over figures a US company filed with the SEC, plus prices from Yahoo Finance. A claim that uses a figure missing from those facts scores zero. A decision needs a lead of 2 points; otherwise the answer is WAIT.

```
pip install -r requirements.txt
streamlit run app.py
```

The saved Vertiv debate opens without a key: bull 7, bear 6, WAIT. It was written with an AI model playing every role in turn. A new debate sends one request per role to Claude and needs `ANTHROPIC_API_KEY`; without a key the app shows the prompts to paste. That live path has only been tested with a stand-in for the API. Set `SEC_USER_AGENT` to your name and contact, which the SEC asks for.

The check catches invented figures, not weak reasoning or a figure used in the wrong place. Not investment advice.
