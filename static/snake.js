(function () {
  const canvas = document.getElementById("snakeCanvas");
  const ctx = canvas.getContext("2d");
  const scoreNode = document.getElementById("score");
  const bestNode = document.getElementById("best");
  const startButton = document.getElementById("startButton");
  const overlay = document.getElementById("gameOverlay");
  const overlayTitle = document.getElementById("overlayTitle");
  const overlayText = document.getElementById("overlayText");
  const statusNode = document.getElementById("gameStatus");

  const cells = 20;
  const size = canvas.width / cells;
  let snake;
  let food;
  let direction;
  let nextDirection;
  let score;
  let timer;
  let running = false;
  let best = Number(localStorage.getItem("snakeBest") || 0);
  bestNode.textContent = best;

  function reset() {
    snake = [{ x: 10, y: 10 }, { x: 9, y: 10 }, { x: 8, y: 10 }];
    direction = { x: 1, y: 0 };
    nextDirection = { x: 1, y: 0 };
    score = 0;
    scoreNode.textContent = "0";
    placeFood();
  }

  function placeFood() {
    do {
      food = {
        x: Math.floor(Math.random() * cells),
        y: Math.floor(Math.random() * cells)
      };
    } while (snake.some(part => part.x === food.x && part.y === food.y));
  }

  function draw() {
    ctx.fillStyle = "#e9e3d6";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.strokeStyle = "rgba(32,31,26,.07)";
    ctx.lineWidth = 1;
    for (let i = 1; i < cells; i++) {
      ctx.beginPath();
      ctx.moveTo(i * size, 0);
      ctx.lineTo(i * size, canvas.height);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i * size);
      ctx.lineTo(canvas.width, i * size);
      ctx.stroke();
    }

    ctx.fillStyle = "#e5a36f";
    ctx.beginPath();
    ctx.arc(food.x * size + size / 2, food.y * size + size / 2, size * .34, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#9a8060";
    ctx.fillRect(food.x * size + size * .48, food.y * size + 3, size * .12, size * .22);

    snake.forEach((part, index) => {
      ctx.fillStyle = index === 0 ? "#201f1a" : "#7f715d";
      roundRect(ctx, part.x * size + 2, part.y * size + 2, size - 4, size - 4, index === 0 ? 8 : 6);
    });
  }

  function roundRect(context, x, y, width, height, radius) {
    context.beginPath();
    context.roundRect(x, y, width, height, radius);
    context.fill();
  }

  function step() {
    direction = nextDirection;
    const head = { x: snake[0].x + direction.x, y: snake[0].y + direction.y };
    const hitWall = head.x < 0 || head.x >= cells || head.y < 0 || head.y >= cells;
    const hitSelf = snake.some(part => part.x === head.x && part.y === head.y);

    if (hitWall || hitSelf) {
      endGame();
      return;
    }

    snake.unshift(head);
    if (head.x === food.x && head.y === food.y) {
      score++;
      scoreNode.textContent = score;
      if (score > best) {
        best = score;
        bestNode.textContent = best;
        localStorage.setItem("snakeBest", String(best));
      }
      placeFood();
    } else {
      snake.pop();
    }
    draw();
  }

  function startGame() {
    clearInterval(timer);
    reset();
    running = true;
    overlay.classList.add("hidden");
    startButton.textContent = "Начать заново";
    statusNode.textContent = "Игра идёт";
    draw();
    timer = setInterval(step, 110);
  }

  function endGame() {
    clearInterval(timer);
    running = false;
    overlay.classList.remove("hidden");
    overlayTitle.textContent = "Игра окончена";
    overlayText.textContent = `Счёт: ${score}. Нажмите «Начать заново».`;
    statusNode.textContent = "Пауза";
  }

  function setDirection(next) {
    const opposite = direction.x + next.x === 0 && direction.y + next.y === 0;
    if (!opposite) nextDirection = next;
  }

  window.addEventListener("keydown", event => {
    const keys = {
      ArrowUp: { x: 0, y: -1 }, w: { x: 0, y: -1 }, W: { x: 0, y: -1 },
      ArrowDown: { x: 0, y: 1 }, s: { x: 0, y: 1 }, S: { x: 0, y: 1 },
      ArrowLeft: { x: -1, y: 0 }, a: { x: -1, y: 0 }, A: { x: -1, y: 0 },
      ArrowRight: { x: 1, y: 0 }, d: { x: 1, y: 0 }, D: { x: 1, y: 0 }
    };
    if (keys[event.key]) {
      event.preventDefault();
      if (!running) startGame();
      setDirection(keys[event.key]);
    }
  });

  document.querySelectorAll("[data-direction]").forEach(button => {
    button.addEventListener("click", () => {
      if (!running) startGame();
      const directions = {
        up: { x: 0, y: -1 },
        down: { x: 0, y: 1 },
        left: { x: -1, y: 0 },
        right: { x: 1, y: 0 }
      };
      setDirection(directions[button.dataset.direction]);
    });
  });

  startButton.addEventListener("click", startGame);
  reset();
  draw();
})();
