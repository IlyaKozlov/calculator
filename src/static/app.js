const displayValue = document.querySelector('#display-value');
const previousExpression = document.querySelector('#previous-expression');
const errorMessage = document.querySelector('#error-message');
const operatorButtons = [...document.querySelectorAll('[data-operation]')];
const historyList = document.querySelector('#history-list');
const emptyHistory = document.querySelector('#empty-history');
const historyOperationFilter = document.querySelector('#history-operation-filter');

let currentValue = '';
let firstValue = null;
let operation = null;
let waitingForSecondValue = false;
let lastExpression = '';
let historyItems = [];
let isAuthenticated = false;


function render() {
  displayValue.textContent = currentValue || '0';
  previousExpression.textContent = firstValue !== null && operation
    ? `${formatNumber(firstValue)} ${operation === '*' ? '×' : operation}`
    : lastExpression;
  operatorButtons.forEach((button) => button.classList.toggle('is-selected', button.dataset.operation === operation));
}

function formatNumber(value) {
  return Number.isInteger(value) ? String(value) : String(Number(value.toFixed(10)));
}

function showError(message) {
  errorMessage.textContent = message;
}

function updateAccessControls() {
  operatorButtons.forEach((button) => {
    const restricted = ['*', '/'].includes(button.dataset.operation);
    button.disabled = restricted && !isAuthenticated;
    button.title = button.disabled ? 'Доступно после входа' : '';
  });
  const historyButton = document.querySelector('#history-button');
  historyButton.disabled = !isAuthenticated;
  historyButton.title = historyButton.disabled ? 'История доступна после входа' : '';
}


function renderHistory() {
  historyList.replaceChildren();
  emptyHistory.hidden = historyItems.length > 0;
  historyItems.forEach(({ expression, result }) => {
    const item = document.createElement('li');
    const expressionElement = document.createElement('span');
    const resultElement = document.createElement('strong');
    item.className = 'history__item';
    expressionElement.textContent = expression;
    resultElement.textContent = result;
    item.append(expressionElement, resultElement);
    historyList.appendChild(item);
  });
}

function getHistoryResult(firstNumber, operation, secondNumber) {
  if (operation === '+') return firstNumber + secondNumber;
  if (operation === '-') return firstNumber - secondNumber;
  if (operation === '*') return firstNumber * secondNumber;
  if (operation === '/' && secondNumber !== 0) return firstNumber / secondNumber;
  return null;
}

async function loadHistory() {
  try {
    const params = new URLSearchParams();
    if (historyOperationFilter.value) params.set('operation', historyOperationFilter.value);
    const response = await fetch(`/history?${params}`);
    if (!response.ok) throw new Error('Не удалось загрузить историю');
    const savedItems = await response.json();

    historyItems = savedItems
      .reverse()
      .map(({ first_number, operation, second_number }) => {
        const result = getHistoryResult(first_number, operation, second_number);
        if (result === null) return null;
        return {
          operation,
          expression: `${formatNumber(first_number)} ${operation === '*' ? '×' : operation} ${formatNumber(second_number)} =`,
          result: formatNumber(result),
        };
      })
      .filter(Boolean);
    renderHistory();
  } catch (error) {
    showError(error.message);
  }
}

function inputNumber(number) {
  showError('');
  if (waitingForSecondValue) {
    currentValue = '';
    waitingForSecondValue = false;
  }
  if (currentValue === '0') currentValue = '';
  if (currentValue.length < 16) currentValue += number;
  render();
}

function inputDecimal() {
  showError('');
  if (waitingForSecondValue) {
    currentValue = '0';
    waitingForSecondValue = false;
  }
  if (!currentValue) currentValue = '0';
  if (!currentValue.includes('.')) currentValue += '.';
  render();
}

function chooseOperation(nextOperation) {
  if (['*', '/'].includes(nextOperation) && !isAuthenticated) {
    showError('Войдите, чтобы использовать умножение и деление');
    return;
  }
  showError('');
  if (!currentValue && firstValue === null) return;
  if (firstValue !== null && !waitingForSecondValue) calculate(false);
  firstValue = Number(currentValue);
  operation = nextOperation;
  waitingForSecondValue = true;
  render();
}

async function calculate(showResult = true) {
  if (firstValue === null || operation === null || waitingForSecondValue || !currentValue) return;
  const secondValue = Number(currentValue);
  try {
    const response = await fetch('/calculations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({
        firstNumber: firstValue,
        secondNumber: secondValue,
        operation,
      }),
    });
    if (!response.ok) {
      const data = await response.json();
      throw new Error(data.detail || 'Не удалось выполнить вычисление');
    }
    const result = await response.json();
    lastExpression = `${formatNumber(firstValue)} ${operation === '*' ? '×' : operation} ${formatNumber(secondValue)} =`;
    currentValue = formatNumber(result);
    if (!historyOperationFilter.value || historyOperationFilter.value === operation) {
      historyItems.unshift({ operation, expression: lastExpression, result: currentValue });
      renderHistory();
    }
    firstValue = null;
    operation = null;
    waitingForSecondValue = false;
    render();
  } catch (error) {
    showError(error.message);
  }
}

function clearCalculator() {
  currentValue = '';
  firstValue = null;
  operation = null;
  lastExpression = '';
  waitingForSecondValue = false;
  showError('');
  render();
}

document.querySelectorAll('[data-number]').forEach((button) => button.addEventListener('click', () => inputNumber(button.dataset.number)));
document.querySelector('[data-action="decimal"]').addEventListener('click', inputDecimal);
document.querySelectorAll('[data-operation]').forEach((button) => button.addEventListener('click', () => chooseOperation(button.dataset.operation)));
document.querySelector('[data-action="equals"]').addEventListener('click', () => calculate());
document.querySelector('[data-action="clear"]').addEventListener('click', clearCalculator);
document.querySelector('[data-action="backspace"]').addEventListener('click', () => {
  if (!waitingForSecondValue) currentValue = currentValue.slice(0, -1);
  render();
});


historyOperationFilter.addEventListener('change', loadHistory);

document.querySelector('#clear-history').addEventListener('click', async () => {
  try {
    const response = await fetch('/history', {
      method: 'DELETE',
    });
    if (!response.ok) throw new Error('Не удалось очистить историю');
    historyItems = [];
    renderHistory();
  } catch (error) {
    showError(error.message);
  }
});

document.querySelectorAll('[data-view]').forEach((tab) => tab.addEventListener('click', () => {
  if (tab.dataset.view === 'history-view' && !isAuthenticated) {
    showError('Войдите, чтобы открыть историю');
    return;
  }
  document.querySelectorAll('.view').forEach((view) => {
    view.hidden = view.id !== tab.dataset.view;
  });
  document.querySelectorAll('[data-view]').forEach((item) => item.classList.toggle('is-active', item === tab));
}));

document.addEventListener('keydown', (event) => {
  if (/^[0-9]$/.test(event.key)) inputNumber(event.key);
  else if (event.key === '.') inputDecimal();
  else if ('+-*/'.includes(event.key)) chooseOperation(event.key);
  else if (event.key === 'Enter' || event.key === '=') calculate();
  else if (event.key === 'Escape') clearCalculator();
  else if (event.key === 'Backspace') document.querySelector('[data-action="backspace"]').click();
});

async function authenticate(url, form) {
  const response = await fetch(url, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(Object.fromEntries(new FormData(form))),
  });
  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.detail || 'Ошибка авторизации');
  }
  return response.json();
}

function switchAuthTab(formId) {
  document.querySelectorAll('.auth-form').forEach((form) => {
    form.hidden = form.id !== formId;
  });
  document.querySelectorAll('[data-auth-view]').forEach((tab) => {
    const isActive = tab.dataset.authView === formId;
    tab.classList.toggle('is-active', isActive);
    tab.setAttribute('aria-selected', String(isActive));
  });
}

function openAuth() {
  const authView = document.querySelector('#auth-view');
  authView.hidden = false;
  switchAuthTab('login-form');
  document.querySelector('#auth-button').setAttribute('aria-expanded', 'true');
  document.querySelector('#auth-error').textContent = '';
  document.querySelector('#login-form input[name="username"]').focus();
}

function closeAuth() {
  document.querySelector('#auth-view').hidden = true;
  document.querySelector('#auth-button').setAttribute('aria-expanded', 'false');
}

function setAuthenticatedUser(user) {
  isAuthenticated = true;
  updateAccessControls();
  document.querySelector('#current-user').textContent = `Пользователь: ${user.username}`;
  document.querySelector('#logout-button').hidden = false;
  document.querySelector('#auth-button').textContent = 'Аккаунт';
  closeAuth();
  loadHistory();
}

function setAnonymousUser() {
  isAuthenticated = false;
  updateAccessControls();
  document.querySelector('#calculator-button').click();
  document.querySelector('#current-user').textContent = 'Вы не вошли';
  document.querySelector('#logout-button').hidden = true;
  document.querySelector('#auth-button').textContent = 'Войти';
}

async function checkAuth() {
  const response = await fetch('/auth/me');
  if (response.ok) setAuthenticatedUser(await response.json());
  else setAnonymousUser();
}

document.querySelector('#auth-button').addEventListener('click', openAuth);
document.querySelectorAll('[data-auth-view]').forEach((tab) => {
  tab.addEventListener('click', () => {
    switchAuthTab(tab.dataset.authView);
    document.querySelector('#auth-error').textContent = '';
  });
});
document.querySelector('#close-auth-button').addEventListener('click', closeAuth);
document.querySelector('#auth-view').addEventListener('click', (event) => {
  if (event.target === event.currentTarget) closeAuth();
});
document.querySelector('#login-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  try { setAuthenticatedUser(await authenticate('/auth/login', event.currentTarget)); }
  catch (error) { document.querySelector('#auth-error').textContent = error.message; }
});
document.querySelector('#register-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  try { setAuthenticatedUser(await authenticate('/auth/register', event.currentTarget)); }
  catch (error) { document.querySelector('#auth-error').textContent = error.message; }
});
document.querySelector('#logout-button').addEventListener('click', async () => {
  await fetch('/auth/logout', {method: 'POST'});
  setAnonymousUser();
  historyItems = [];
  renderHistory();
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !document.querySelector('#auth-view').hidden) closeAuth();
});

render();
renderHistory();
updateAccessControls();
checkAuth();
