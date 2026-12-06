---
name: messaging-reliability
description: 修改 RabbitMQ/Kafka、MySQL outbox、任务租约、重试、消费者去重或多 MCP Worker 时使用。
---

# 消息与任务可靠性

RabbitMQ 只传任务 ID；MySQL 是任务状态权威来源。提交、状态变更和对应 outbox 必须在同一事务中完成。领取要用行锁、数据库时间、owner、lease 和 `execution_version`；完成、续租和取消都要校验同一组 fencing 条件。

普通执行失败按当前策略最多三次；前两次在事务中写回 queued 并添加新的 Rabbit outbox，第三次才进入 failed/dead-letter。旧执行者或租约过期执行者的完成必须返回 stale，不得覆盖新结果。

Kafka 消费者先在 MySQL 事务中按 `(projection_name,event_id)` 去重/更新投影，事务成功后再提交 offset。故障测试至少覆盖重复消息、broker 短暂不可用、Worker 停止后接管、恢复旧 Worker 和进程重启。

多 MCP Worker 必须共享 MySQL、RabbitMQ、Kafka 和媒体存储；ZooKeeper 只负责注册发现，Proxy 才负责 JSON-RPC 转发。Agent 的 `AVPLAYER_MCP_URL` 不能仍然指向单个 Worker。
