(function () {
  "use strict";
  // The buttons of a comment card in an editor. The editor makes each
  // `button(label, onclick, class, title)`, the `spacer` and the `trash` in its
  // own look; `change(status, message)` saves a new state.
  function commentActions(status, { button, spacer, trash, edit, reply, change }) {
    const resolve = (cls, title) => button("✓ Resolve", () => change("done", "Comment resolved"), cls, title);
    if (status === "open") {
      return [button("Edit", edit, "ghost"), spacer, resolve("", "You handled it; it leaves the agent's list"), trash];
    }
    if (status === "review") {
      return [button("Reply", reply, "ghost", "Ask the agent for more; reopens the comment"), spacer,
        resolve("primary", "The agent's change is fine"), trash];
    }
    return [button("Reopen", () => change("open", "Comment reopened for the agent"), "ghost", "Send it back to the agent"),
      spacer, trash];
  }
  Trazo.commentActions = commentActions;
})();
