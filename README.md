# 潮帧 · 贝壳摆件滚筒抛光停机预估

根据试抛曲线安排下一次停机测量，批次在正面、边沿和背面均通过复测后才能离筒。

潮砂摆件作坊六人共用两台滚筒。过去靠前一天写在机身上的分钟数安排停机，但同锅体积与表面粗糙度并不总相同。领料单漏写磨料会导致不同配方合锅，手持仪只测正面也可能漏掉较粗的边缘。这里把批次、历史试抛、当锅读数、余时估算和质检签字串起来，交付下道装配的离筒状态。所有示例曲线、设备额定载荷和工艺阈值都为合成数据。

| 模块 | 操作与规则 |
|---|---|
| 排鼓 | 装料总质量须在滚筒范围内。同锅各批使用相同磨料配方，已经装入其他滚筒或完成的批次不会再次装入。 |
| 测量 | 每批从第 0 分钟做粗糙度基线，按批次的时间顺序补后续记录；每次记录更新测量版本。 |
| 余时估算 | Worker 用同配方共用的启用版模型预测各批剩余分钟，最慢一批决定预计停机检查分钟。同锅新测量会使旧结果过期。 |
| 离筒质检 | 各批实测达标后发起离筒。主管独立抽查每批正面、边沿和背面，任一超限则回抛并要求新的实测记录。 |

## 快速启动

```sh
cp .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

网关在 `http://127.0.0.1:18381`。FastAPI 直连为 `19381`，本机 PostgreSQL 为 `17881`。在 `GET /openapi.json` 查看请求字段。五个服务为 gateway、backend、worker、db、redis。

```sh
ORIGIN=http://127.0.0.1:18381
TOKEN=$(curl -fsS "$ORIGIN/auth/login" -H 'Content-Type: application/json' \
  -d '{"username":"operator","password":"operator-hexin-demo"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["access_token"])')
curl -fsS "$ORIGIN/batches" -H "Authorization: Bearer $TOKEN"
```

| 演示角色 | 演示密码 | 操作 |
|---|---|---|
| viewer | viewer-hexin-demo | 查看批次、滚筒、估算及质检 |
| operator | operator-hexin-demo | 登记批次、合锅、报送测量、申请估算和离筒 |
| admin | admin-hexin-demo | 登记与封存试抛曲线、提交模型重训、独立采样和签字、查看审计；可协助登记、合锅和估算 |

## 演示日

1. 08:20 领出 `SH-17A` 3.2 kg 和 `SH-17B` 2.1 kg。磨料配方均为 `fine`，放入额定 8 kg 的 `DR-08`。
2. 08:25 从 `SH-17-roughness.csv` 记录两批的 0 分钟粗糙度 6.2 µm 和 5.7 µm。
3. 08:45 抽测到约 20 分钟的粗糙度 3.4 µm 和 3.1 µm，申请估算。工位用预计分钟安排下一次测量。
4. 09:25 最新测量为 1.21 µm 和 1.43 µm，均达各自阈值，排程刷新为可申请离筒。
5. 09:35 离筒质检时 B 批边沿仍为 1.62 µm，超过 1.5 µm。班组回抛，原离筒单保留为不通过。
6. 09:46 两批重新报告 70 分钟之后的测量并获取新估算。主管独立复测，B 批边沿降到 1.41 µm。
7. 09:55 六个抽样全部达标，离筒单通过，两批同步释放。下一锅可以使用释放的滚筒。

## 训练与结果

每条试抛自第 0 分钟开始，在首次达到目标粗糙度时结束。训练过程从曲线中间检查点派生样本，标签为结束分钟减去该点分钟。输入包括贝壳类型、批次质量、总装入质量、粗糙度阈值、滚筒分钟、初始和最新粗糙度及平均改善速率。模型使用随机种子 32 的 96 棵回归树。达到实测阈值的批次记 0 分钟。

同配方的估算共用一版启用模型，逐版管理。每个品种封存一批试抛曲线作为历次验收的固定考题，封存曲线不参与训练，已经训进待启用或启用版模型的曲线不能再封存。提交重训要求每配方至少十二条未封存曲线且每个品种至少四条，每个品种至少一条封存曲线。首版训练完成封存集验算后即启用；重训版与在用版在封存曲线上逐品种比较平均绝对误差，所有品种都没有变大才一次性切换，否则记为不通过，在用版不变。同配方可并发提交重训，先提交的版本若后算完，不会覆盖已经启用的后提交版本，记为被取代。验收期间估算照常使用在用版。

估算单在接单时固定模型版本：换版后新接的估算用新版，已排队的仍按接单时的版本计算，结果带实际使用的版号。每批至少有 0 分钟和第 10 分钟后的观测才能申请估算。估算同时保存所用模型的训练曲线 ID 及测量版本，使输出可复算。种子数据已为两个配方封存验收曲线并提交首版训练，worker 算完即启用。

估算决定下次检查的排程。离筒仍需当前实测达标和独立抽查六处的本例实证。

| 请求 | 功能 |
|---|---|
| `GET /drums`、`GET/POST /batches` | 查滚筒及批次，登记领料 |
| `POST /drums/{id}/runs`、`GET /runs/{id}` | 校验合锅后开始，查看在锅批次 |
| `GET/POST /runs/{id}/roughness` | 报送和读取粗糙度检查点 |
| `GET/POST /trials`、`POST /trials/{id}/seal` | 查试抛档案、登记已达标的完整曲线、封存曲线供验收 |
| `GET/POST /recipes/{recipe}/models`、`GET /recipes/{recipe}/models/{version}` | 查模型版本或提交重训 |
| `POST /runs/{id}/forecasts`、`GET /forecasts/{id}` | 启动或查看预测 |
| `POST /runs/{id}/unload-reviews` | 发起离筒检查 |
| `GET /unload-reviews/{id}`、`POST /unload-reviews/{id}/samples`、`POST /unload-reviews/{id}/decision` | 查询、采样、签字 |

角色见 `core/access.py`、`migrations/001_core.sql`、`scripts/seed_demo.py` 和路由鉴权。材料类型、配方和采样位置见 `domain/inputs.py`、`migrations/010_materials_and_drums.sql`、`030_trials_and_forecasts.sql`、`040_unload_review.sql`。批次、滚筒及离筒状态转换见 SQL 约束与 `domain/runs.py`、`domain/unload_reviews.py`。

## 工程结构

| 服务或目录 | 技术与职责 |
|---|---|
| gateway | Nginx 代理 FastAPI 请求 |
| backend | Python 3.11、FastAPI、JWT、psycopg |
| worker | scikit-learn 训练与估算，Redis 保存健康心跳 |
| db | PostgreSQL 16 保存卷宗、检查点、估算和复验 |
| `backend/domain/` | 排鼓、测量、试抛、估算和离筒 |
| `backend/migrations/` | 实体约束和迁移 |
| `backend/scripts/seed_demo.py` | 演示载荷、粗糙度历史和账号，支持反复执行 |

本地修改后运行 `docker compose up -d --build --wait` 重建。配置见 `.env.example`，设置 `SEED_DEMO=false` 可关闭样本。将本机开发以外的口令和 JWT 密钥换为独立配置。可用 `docker compose down -v --remove-orphans` 清空演示数据。MIT License。
