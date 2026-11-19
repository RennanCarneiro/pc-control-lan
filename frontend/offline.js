// A tela offline não executa ações remotas; somente tenta recarregar.
document.getElementById('retry-connection').addEventListener('click', () => {
  window.location.reload();
});
