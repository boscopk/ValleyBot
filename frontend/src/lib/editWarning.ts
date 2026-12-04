// "Não mostrar de novo" do aviso de edição (ChatMessage). Fica no navegador.
const KEY = 'valleybot:skip-edit-warning';

export const shouldWarnOnEdit = (): boolean => {
  try {
    return localStorage.getItem(KEY) !== '1';
  } catch {
    return true;
  }
};

export const skipEditWarning = (): void => {
  try {
    localStorage.setItem(KEY, '1');
  } catch {
    // modo privado sem storage: só vai continuar avisando
  }
};
