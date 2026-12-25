/* taskList(root) -> { refresh() }: writes "N of M tasks completed" into root's .task-list__summary,
   counting every .task-list__item inside root (one list or several groups). Done means data-state="done". */
(function () {
  function taskList(root) {
    const summary = root.querySelector('.task-list__summary');
    if (!summary) throw new Error('taskList: needs a .task-list__summary inside the root');
    const refresh = () => {
      const total = root.querySelectorAll('.task-list__item').length;
      const done = root.querySelectorAll('.task-list__item[data-state="done"]').length;
      summary.textContent = `${done} of ${total} tasks completed`;
    };
    refresh();
    return { refresh };
  }
  window.taskList = taskList;
})();
