// Regole per site/app.js: quelle consigliate da ESLint, più il divieto di costruire HTML da testo.
const js = require("@eslint/js");
const globals = require("globals");

module.exports = [
  js.configs.recommended,
  {
    files: ["site/app.js"],
    languageOptions: { ecmaVersion: 2022, sourceType: "script", globals: globals.browser },
    rules: {
      "no-restricted-properties": ["error",
        { property: "innerHTML", message: "Niente HTML da testo: usa textContent o createElement." },
        { property: "outerHTML", message: "Niente HTML da testo: usa textContent o createElement." },
        { property: "insertAdjacentHTML", message: "Niente HTML da testo: usa textContent o createElement." }],
      "no-var": "error",
      "prefer-const": "error",
      eqeqeq: "error",
    },
  },
];
