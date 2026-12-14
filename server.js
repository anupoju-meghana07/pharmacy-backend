const path = require("path");
const jsonServer = require("json-server");

const server = jsonServer.create();
const dbPath = path.join(__dirname, "db.json");
const router = jsonServer.router(dbPath);
const middlewares = jsonServer.defaults();

server.use(middlewares);
server.use(jsonServer.bodyParser);

// Lightweight health check / keep-alive endpoint
server.get("/health", (req, res) => {
  const db = router.db;
  res.json({
    ok: true,
    users: db.get("users").size().value(),
    medicines: db.get("medicines").size().value(),
    orders: db.get("orders").size().value(),
    timestamp: new Date().toISOString()
  });
});

// Serve db.json REST endpoints on both /api/* and root /*
server.use("/api", router);
server.use(router);

const port = process.env.PORT || 3000;
server.listen(port, "0.0.0.0", () => {
  console.log(`PharmaCare JSON Server is running on port ${port}`);
});
