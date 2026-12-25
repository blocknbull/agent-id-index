# Add or fix an app

The app must check for a Binance AI Agent ID, in a contract or in the product.

1. Edit `data/apps.json`. Copy an existing entry.
2. Give a one-line description in English (`what_en`) and Chinese (`what_zh`). If you only write one, say so and we will add the other.
3. For each contract give the address, its role, and `source_url`: a page on the project's own site, docs or GitHub that shows the address.
4. Leave out `details`. We fill that in after reading the verified source.
5. Run `python3 tools/check.py --chain`, then open a pull request.

Not comfortable with JSON? Open an issue with the same facts.

If you run the app, say so. It does not count against you.
