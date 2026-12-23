import js from "@eslint/js";
import globals from "globals";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import tseslint from "typescript-eslint";

export default tseslint.config(
  // Build output and generated router types. `contributors/` is Markdown the
  // agents read as instructions (and the installers beside it): it is not
  // JavaScript this config has anything to say about.
  {
    ignores: ["build", ".react-router", "contributors"],
  },
  {
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    files: ["**/*.{ts,tsx}"],
    languageOptions: {
      ecmaVersion: 2020,
      globals: globals.browser,
    },
    plugins: {
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": [
        "warn",
        { allowConstantExport: true },
      ],
      // Classes are composed with `tv` from `tailwind-variants` and nothing
      // else. A component fresh from `shadcn add` fails here until its `cn` and
      // `cva` calls are `tv` contracts.
      "no-restricted-imports": [
        "error",
        {
          paths: [
            ...["cn", "clsx", "class-variance-authority", "tailwind-merge"].map(
              (name) => ({
                name,
                message: "Compose classes with `tv` from `tailwind-variants`.",
              }),
            ),
            {
              name: "tailwind-variants",
              importNames: ["cn", "cnMerge", "cx"],
              message: "Compose classes with `tv`.",
            },
          ],
          patterns: [
            {
              group: ["**/utils.class-names"],
              message: "Compose classes with `tv` from `tailwind-variants`.",
            },
          ],
        },
      ],
    },
  },
);
