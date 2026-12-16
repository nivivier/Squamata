// Tout ce que l'interface de Squama utilise de CodeMirror, exposé dans window.CM.
export { EditorState, Compartment, StateEffect, StateField, Prec } from "@codemirror/state";
export {
  EditorView, keymap, lineNumbers, highlightActiveLine, highlightActiveLineGutter,
  drawSelection, Decoration, highlightSpecialChars, placeholder, rectangularSelection,
} from "@codemirror/view";
export { history, defaultKeymap, historyKeymap, indentWithTab, toggleComment, lineComment, lineUncomment, undo, redo, undoDepth, redoDepth, selectAll } from "@codemirror/commands";
export {
  indentOnInput, bracketMatching, indentUnit, syntaxHighlighting, HighlightStyle, syntaxTree,
} from "@codemirror/language";
export {
  autocompletion, completionKeymap, closeBrackets, closeBracketsKeymap, completeFromList, startCompletion,
} from "@codemirror/autocomplete";
export { searchKeymap, highlightSelectionMatches } from "@codemirror/search";
export { linter, setDiagnostics, lintGutter } from "@codemirror/lint";
export { python, localCompletionSource } from "@codemirror/lang-python";
export { tags } from "@lezer/highlight";
