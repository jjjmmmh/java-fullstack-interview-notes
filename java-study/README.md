[返回仓库总览](../README.md)

# Java 全栈每日八股文

这里汇总 [study bot](grokbot://app/v1/sidebar?tab=overview) 每天推送的面试题全文，方便复习。计划从 2026-11-04 起，按一个月冲刺：第 1 周 Java / JVM / 集合并发 / MySQL / Redis，第 2 周 Spring Boot / 事务 / MyBatis / 消息缓存，第 3 周 Vue3 + Linux，第 4 周 Docker 与面试。四周结束后，从 2026-12-02 起改为综合错题与高频题轮换。

每天大约上午 9:00（Asia/Shanghai）会推到聊天，同时把当天全文存到本目录，并更新下面的索引。文中的业务案例都是**教学示例**，不是已核实的事故，也不要直接当作个人项目经历。

## 索引

| 日期 | 进度 | 文档 | 题目 |
| --- | --- | --- | --- |
| 2026-11-04 | 第 1 周第 1 天 | [2026-11-04-第1周第1天-Java基础.md](./2026-11-04-第1周第1天-Java基础.md) | equals 与 hashCode；String 不可变；异常体系；泛型擦除（已按 ELI5 零基础口径重写） |
| 2026-11-04 | 当天加更 | [2026-11-04-补充-集合并发入门.md](./2026-11-04-补充-集合并发入门.md) | ArrayList 与 LinkedList；HashMap put；ConcurrentHashMap；线程池参数（已按 ELI5 零基础口径重写） |
| 2026-11-05 | 第 1 周第 2 天 | [2026-11-05-第1周第2天-集合并发-JVM-MySQL-Redis.md](./2026-11-05-第1周第2天-集合并发-JVM-MySQL-Redis.md) | HashMap 与 ConcurrentHashMap；堆分代与 GC；最左前缀；缓存穿透 / 击穿 / 雪崩（已按 ELI5 零基础口径重写） |
| 2026-11-06 | 第 1 周第 3 天 | [2026-11-06-第1周第3天-锁-JVM内存-隔离级别-分布式锁.md](./2026-11-06-第1周第3天-锁-JVM内存-隔离级别-分布式锁.md) | synchronized 与 ReentrantLock；堆 / 栈 / 元空间；事务隔离；Redis 分布式锁（已按 ELI5 零基础口径重写） |
| 2026-11-07 | 第 1 周第 4 天 | [2026-11-07-第1周第4天-volatile-GCRoots-B+树-持久化.md](./2026-11-07-第1周第4天-volatile-GCRoots-B+树-持久化.md) | volatile；GC Roots；InnoDB B+树；RDB 与 AOF（已按 ELI5 零基础口径重写） |
| 2026-11-08 | 第 1 周第 5 天 | [2026-11-08-第1周第5天-线程池-回表-循环依赖-Vue响应式.md](./2026-11-08-第1周第5天-线程池-回表-循环依赖-Vue响应式.md) | 线程池；回表与覆盖索引；Spring 循环依赖；ref 与 reactive（已按 ELI5 零基础口径重写） |
| 2026-11-09 | 第 1 周第 6 天 | [2026-11-09-第1周第6天-ThreadLocal-MVCC-过期淘汰-事务失效.md](./2026-11-09-第1周第6天-ThreadLocal-MVCC-过期淘汰-事务失效.md) | ThreadLocal；MVCC；Redis 过期与淘汰；@Transactional 失效（已按 ELI5 零基础口径重写） |
| 2026-11-10 | 第 1 周第 7 天 | [2026-11-10-第1周第7天-CAS-索引失效-computed-CPU排查.md](./2026-11-10-第1周第7天-CAS-索引失效-computed-CPU排查.md) | CAS 与 ABA；索引失效；computed / watch；CPU 升高排查（已按 ELI5 零基础口径重写） |
| 2026-11-11 | 第 2 周第 1 天 | [2026-11-11-第2周第1天-自动配置-MyBatis缓存-类加载-组件通信.md](./2026-11-11-第2周第1天-自动配置-MyBatis缓存-类加载-组件通信.md) | Spring Boot 自动配置；MyBatis #{} 与缓存；类加载；Vue 组件通信（已按 ELI5 零基础口径重写） |
| 2026-11-12 | 第 2 周第 2 天 | [2026-11-12-第2周第2天-AOP-事务传播-消息可靠-缓存一致.md](./2026-11-12-第2周第2天-AOP-事务传播-消息可靠-缓存一致.md) | Spring AOP；事务传播；消息不丢不重；Cache-Aside（已按 ELI5 零基础口径重写） |
| 2026-11-13 | 第 2 周第 3 天 | [2026-11-13-第2周第3天-Bean生命周期-分布式事务-N+1-生命周期.md](./2026-11-13-第2周第3天-Bean生命周期-分布式事务-N+1-生命周期.md) | Bean 生命周期；分布式事务；MyBatis N+1；Vue 生命周期（已按 ELI5 零基础口径重写） |
| 2026-11-14 | 第 2 周第 4 天 | [2026-11-14-第2周第4天-MVC-死信延迟-Redis结构-慢SQL.md](./2026-11-14-第2周第4天-MVC-死信延迟-Redis结构-慢SQL.md) | Spring MVC；死信与延迟队列；Redis 数据结构；慢 SQL 排查（已按 ELI5 零基础口径重写） |
| 2026-11-15 | 第 2 周第 5 天 | [2026-11-15-第2周第5天-Async-分页插件-幂等-响应式原理.md](./2026-11-15-第2周第5天-Async-分页插件-幂等-响应式原理.md) | @Async；MyBatis 插件与分页；接口幂等；Vue3 响应式原理（已按 ELI5 零基础口径重写） |
| 2026-11-16 | 第 2 周第 6 天 | [2026-11-16-第2周第6天-全局异常-连接池-主从复制-权限路由.md](./2026-11-16-第2周第6天-全局异常-连接池-主从复制-权限路由.md) | 全局异常处理；HikariCP；MySQL 主从复制；Vue Router 权限路由（已按 ELI5 零基础口径重写） |
| 2026-11-17 | 第 2 周第 7 天 | [2026-11-17-第2周第7天-参数校验-定时任务-消息积压-乐观锁.md](./2026-11-17-第2周第7天-参数校验-定时任务-消息积压-乐观锁.md) | 参数校验；@Scheduled 与分布式调度；消息积压；乐观锁与悲观锁（已按 ELI5 零基础口径重写） |
| 2026-11-18 | 第 3 周第 1 天 | [2026-11-18-第3周第1天-nextTick-磁盘排查-CORS-JWT.md](./2026-11-18-第3周第1天-nextTick-磁盘排查-CORS-JWT.md) | nextTick；磁盘与 inode 排查；CORS；JWT 与 Session（已按 ELI5 零基础口径重写） |
| 2026-11-19 | 第 3 周第 2 天 | [2026-11-19-第3周第2天-条件渲染-进程端口-Redis高可用-死锁排查.md](./2026-11-19-第3周第2天-条件渲染-进程端口-Redis高可用-死锁排查.md) | v-if / v-show / v-for 与 key；进程与端口排查；Redis 主从 / 哨兵 / 集群；MySQL 死锁排查（已按 ELI5 零基础口径重写） |
| 2026-11-20 | 第 3 周第 3 天 | [2026-11-20-第3周第3天-Pinia-内存OOM-Nginx-接口限流.md](./2026-11-20-第3周第3天-Pinia-内存OOM-Nginx-接口限流.md) | Pinia 状态管理；Linux 内存与 OOM；Nginx 同域部署；接口限流（已按 ELI5 零基础口径重写） |
| 2026-11-21 | 第 3 周第 4 天 | [2026-11-21-第3周第4天-路由懒加载-systemd-Security-HTTP缓存.md](./2026-11-21-第3周第4天-路由懒加载-systemd-Security-HTTP缓存.md) | 路由懒加载与异步组件；systemd 托管 Java 服务；Spring Security 认证授权；HTTP 缓存（已按 ELI5 零基础口径重写） |
| 2026-11-22 | 第 3 周第 5 天 | [2026-11-22-第3周第5天-自定义指令-crontab-配置优先级-深分页.md](./2026-11-22-第3周第5天-自定义指令-crontab-配置优先级-深分页.md) | 自定义指令与按钮权限；crontab；配置优先级与 Profile；MySQL 深分页（已按 ELI5 零基础口径重写） |
| 2026-11-23 | 第 3 周第 6 天 | [2026-11-23-第3周第6天-keep-alive-文件权限-大Key热Key-Bean作用域.md](./2026-11-23-第3周第6天-keep-alive-文件权限-大Key热Key-Bean作用域.md) | keep-alive 与路由缓存；Linux 文件权限与属主；Redis 大 Key 与热 Key；Spring Bean 作用域（已按 ELI5 零基础口径重写） |
| 2026-11-24 | 第 3 周第 7 天 | [2026-11-24-第3周第7天-请求竞态-文件描述符-顺序消费-分布式ID.md](./2026-11-24-第3周第7天-请求竞态-文件描述符-顺序消费-分布式ID.md) | 请求竞态与 Token 无感刷新；文件描述符与 ulimit；消息顺序消费；分布式 ID（已按 ELI5 零基础口径重写） |
| 2026-11-25 | 第 4 周第 1 天 | [2026-11-25-第4周第1天-镜像容器-Dockerfile-容器JVM内存-接口变慢排查.md](./2026-11-25-第4周第1天-镜像容器-Dockerfile-容器JVM内存-接口变慢排查.md) | 镜像与容器；Dockerfile 打包 Java；容器内存限额与 JVM；接口变慢排查 |
| 2026-11-26 | 第 4 周第 2 天 | [2026-11-26-第4周第2天-数据卷-容器网络-三份日志-异步编排.md](./2026-11-26-第4周第2天-数据卷-容器网络-三份日志-异步编排.md) | 数据卷与绑定挂载；容器网络与端口映射；redo / undo / binlog；CompletableFuture 异步编排 |
| 2026-11-27 | 第 4 周第 3 天 | [2026-11-27-第4周第3天-Compose-优雅停机-超时熔断-插槽.md](./2026-11-27-第4周第3天-Compose-优雅停机-超时熔断-插槽.md) | Docker Compose 与健康检查；优雅停机与 docker stop；超时 / 重试 / 熔断 / 降级；Vue3 插槽 |
| 2026-11-28 | 第 4 周第 4 天 | [2026-11-28-第4周第4天-容器日志-镜像分层多阶段-分库分表-Redis管道事务Lua.md](./2026-11-28-第4周第4天-容器日志-镜像分层多阶段-分库分表-Redis管道事务Lua.md) | 容器日志与轮转；镜像分层 / 多阶段构建 / 密钥进层；分库分表；Redis 管道 / 事务 / Lua |
| 2026-11-29 | 第 4 周第 5 天 | [2026-11-29-第4周第5天-镜像仓库标签-容器CPU限额-启动排查-多级缓存.md](./2026-11-29-第4周第5天-镜像仓库标签-容器CPU限额-启动排查-多级缓存.md) | 镜像仓库 / 标签 / 摘要 / latest；容器 CPU 限额与 docker stats；Spring Boot 启动排查；本地缓存 + Redis 多级缓存 |
| 2026-11-30 | 第 4 周第 6 天 | [2026-11-30-第4周第6天-非root用户-多环境配置-内存泄漏排查-平均负载.md](./2026-11-30-第4周第6天-非root用户-多环境配置-内存泄漏排查-平均负载.md) | 容器非 root / USER / UID 与挂载权限；同一镜像多环境配置；Java 内存泄漏排查；Linux 平均负载与 CPU 使用率 |
| 2026-12-01 | 第 4 周第 7 天 | [2026-12-01-第4周第7天-滚动更新-重启策略-间隙锁-Web安全.md](./2026-12-01-第4周第7天-滚动更新-重启策略-间隙锁-Web安全.md) | 滚动更新与零停机发布；容器重启策略与崩溃循环；MySQL 间隙锁 / Next-Key Lock；XSS / CSRF / SQL 注入 |
| 2026-12-02 | 第 5 周第 1 天 | [2026-12-02-第5周第1天-引用类型-BufferPool-Redis单线程-防抖节流.md](./2026-12-02-第5周第1天-引用类型-BufferPool-Redis单线程-防抖节流.md) | 强/软/弱/虚引用；InnoDB Buffer Pool / 脏页 / checkpoint；Redis 单线程与 I/O 多线程；防抖 / 节流与幂等 |
| 2026-12-03 | 第 5 周第 2 天 | [2026-12-03-第5周第2天-并发工具-金额精度-FactoryBean-TCP握手.md](./2026-12-03-第5周第2天-并发工具-金额精度-FactoryBean-TCP握手.md) | CountDownLatch / CyclicBarrier / Semaphore；DECIMAL 与金额精度；BeanFactory 与 FactoryBean；TCP 握手挥手与 TIME_WAIT / CLOSE_WAIT |
| 2026-12-04 | 第 5 周第 3 天 | [2026-12-04-第5周第3天-锁升级-行锁与索引-v-model-ENTRYPOINT.md](./2026-12-04-第5周第3天-锁升级-行锁与索引-v-model-ENTRYPOINT.md) | synchronized 锁升级；InnoDB 行锁与索引；Vue3 组件 v-model；ENTRYPOINT 与 CMD |
| 2026-12-05 | 第 5 周第 4 天 | [2026-12-05-第5周第4天-线程死锁-JOIN优化-配置类模式-CompositionAPI.md](./2026-12-05-第5周第4天-线程死锁-JOIN优化-配置类模式-CompositionAPI.md) | Java 线程死锁与 jstack；JOIN 与小表驱动大表；@Configuration Full / Lite；Composition API 与组合函数 |
| 2026-12-06 | 第 5 周第 5 天 | [2026-12-06-第5周第5天-直接内存-KEYS与SCAN-事务提交后事件-HTTPS.md](./2026-12-06-第5周第5天-直接内存-KEYS与SCAN-事务提交后事件-HTTPS.md) | 直接内存与 DirectByteBuffer；KEYS 与 SCAN；事务提交后事件；HTTPS / TLS 握手 |
| 2026-12-07 | 第 5 周第 6 天 | [2026-12-07-第5周第6天-G1垃圾回收-依赖注入-SQL执行过程-WebSocket.md](./2026-12-07-第5周第6天-G1垃圾回收-依赖注入-SQL执行过程-WebSocket.md) | G1 的 Region / Young / Mixed / Full GC；构造器注入与 @Autowired / @Resource；SQL 执行过程；长轮询 / SSE / WebSocket |
| 2026-12-08 | 第 5 周第 7 天 | [2026-12-08-第5周第7天-逃逸分析-AQS-changebuffer-虚拟DOM.md](./2026-12-08-第5周第7天-逃逸分析-AQS-changebuffer-虚拟DOM.md) | 逃逸分析 / 标量替换 / 同步省略；AQS 的 state 与等待队列；InnoDB change buffer；虚拟 DOM 与 Vue 3 编译优化 |
| 2026-12-09 | 第 6 周第 1 天 | [2026-12-09-第6周第1天-JMM-索引下推-布隆过滤器-僵尸进程.md](./2026-12-09-第6周第1天-JMM-索引下推-布隆过滤器-僵尸进程.md) | JMM 与 happens-before；索引下推 ICP；布隆过滤器；僵尸进程与孤儿进程 |
| 2026-12-10 | 第 6 周第 2 天 | [2026-12-10-第6周第2天-Integer缓存-ORDERBY排序-路由模式-软硬链接.md](./2026-12-10-第6周第2天-Integer缓存-ORDERBY排序-路由模式-软硬链接.md) | Integer 缓存与自动装箱；ORDER BY 与 filesort；Vue Router hash 与 history 模式；软链接与硬链接 |
| 2026-12-11 | 第 6 周第 3 天 | [2026-12-11-第6周第3天-写时复制列表-跳表-COUNT-事务回滚规则.md](./2026-12-11-第6周第3天-写时复制列表-跳表-COUNT-事务回滚规则.md) | CopyOnWriteArrayList 写时复制；Redis ZSet 与跳表；COUNT(*) / COUNT(1) / COUNT(列)；Spring 事务回滚规则与 rollbackFor |
| 2026-12-12 | 第 6 周第 4 天 | [2026-12-12-第6周第4天-对象布局-EXPLAIN-provide-inject-信号.md](./2026-12-12-第6周第4天-对象布局-EXPLAIN-provide-inject-信号.md) | 对象内存布局与对象头；EXPLAIN 执行计划；Vue3 provide / inject；Linux 信号与 kill / 退出码 |
| 2026-12-13 | 第 6 周第 5 天 | [2026-12-13-第6周第5天-final关键字-自增主键-发布订阅-导航守卫.md](./2026-12-13-第6周第5天-final关键字-自增主键-发布订阅-导航守卫.md) | final / finally / finalize；AUTO_INCREMENT 自增主键与跳号；Redis 发布订阅与 Stream；Vue Router 导航守卫 |
| 2026-12-14 | 第 6 周第 6 天 | [2026-12-14-第6周第6天-接口与抽象类-CHAR与VARCHAR-Bitmap与HyperLogLog-Teleport.md](./2026-12-14-第6周第6天-接口与抽象类-CHAR与VARCHAR-Bitmap与HyperLogLog-Teleport.md) | 接口与抽象类；CHAR 与 VARCHAR；Bitmap 与 HyperLogLog；Vue3 Teleport |
| 2026-12-15 | 第 6 周第 7 天 | [2026-12-15-第6周第7天-LinkedHashMap与LRU-读写锁-LEFTJOIN条件-日志排查.md](./2026-12-15-第6周第7天-LinkedHashMap与LRU-读写锁-LEFTJOIN条件-日志排查.md) | LinkedHashMap 与 LRU；ReentrantReadWriteLock 读写锁；LEFT JOIN 的 ON 与 WHERE；Linux 日志排查 |
| 2026-12-16 | 第 7 周第 1 天 | [2026-12-16-第7周第1天-阻塞队列-WHERE与HAVING-模板引用-自定义注解.md](./2026-12-16-第7周第1天-阻塞队列-WHERE与HAVING-模板引用-自定义注解.md) | 阻塞队列 BlockingQueue；WHERE 与 HAVING；Vue3 模板引用与 defineExpose；自定义注解与 @Retention |
| 2026-12-17 | 第 7 周第 2 天 | [2026-12-17-第7周第2天-线程状态与wait和sleep-DELETE与TRUNCATE与DROP-动态组件-序列化.md](./2026-12-17-第7周第2天-线程状态与wait和sleep-DELETE与TRUNCATE与DROP-动态组件-序列化.md) | 线程状态与 wait / sleep；DELETE、TRUNCATE 与 DROP；Vue3 动态组件 component is；Java 序列化与 serialVersionUID |
| 2026-12-18 | 第 7 周第 3 天 | [2026-12-18-第7周第3天-字符串拼接与常量池-Filter拦截器AOP-Redis哈希槽-Docker构建缓存.md](./2026-12-18-第7周第3天-字符串拼接与常量池-Filter拦截器AOP-Redis哈希槽-Docker构建缓存.md) | String / StringBuilder / StringBuffer 与字符串常量池；Filter、Interceptor 与 AOP；Redis 哈希槽与 CROSSSLOT；Docker 构建缓存与 .dockerignore |
| 2026-12-19 | 第 7 周第 4 天 | [2026-12-19-第7周第4天-泛型擦除-联合索引最左前缀-MyBatis防注入-Vue3监听器.md](./2026-12-19-第7周第4天-泛型擦除-联合索引最左前缀-MyBatis防注入-Vue3监听器.md) | Java 泛型擦除与通配符（PECS）；MySQL 联合索引最左前缀与范围截断；MyBatis `#{}` 与 `${}` 防注入；Vue3 `watch` 与 `watchEffect` |
| 2026-12-20 | 第 7 周第 5 天 | [2026-12-20-第7周第5天-动态代理-JVM溢出排查-缓存双写一致-Linux网络排查.md](./2026-12-20-第7周第5天-动态代理-JVM溢出排查-缓存双写一致-Linux网络排查.md) | JDK 与 CGLIB 动态代理；JVM 堆/元空间/栈溢出排查；Redis 与 MySQL 双写一致性；Linux 网络与 502/超时排查 |
| 2026-12-21 | 第 7 周第 6 天 | [2026-12-21-第7周第6天-ThreadLocal-循环依赖三级缓存-MVCC隔离级别-Vue3响应式.md](./2026-12-21-第7周第6天-ThreadLocal-循环依赖三级缓存-MVCC隔离级别-Vue3响应式.md) | ThreadLocal 原理与内存泄漏；Spring 循环依赖与三级缓存；MySQL 隔离级别与 MVCC / 幻读；Vue3 ref / reactive 与 Proxy 响应式 |
| 2026-12-22 | 第 7 周第 7 天 | [2026-12-22-第7周第7天-线程池-事务传播与失效-缓存三大问题-Docker多阶段构建.md](./2026-12-22-第7周第7天-线程池-事务传播与失效-缓存三大问题-Docker多阶段构建.md) | 线程池 7 参数与拒绝策略；Spring 事务传播行为与失效；Redis 缓存穿透 / 击穿 / 雪崩；Docker 多阶段构建与容器日志治理 |
| 2026-12-23 | 第 8 周第 1 天 | [2026-12-23-第8周第1天-HashMap并发-类加载-B+树回表-Redis持久化.md](./2026-12-23-第8周第1天-HashMap并发-类加载-B+树回表-Redis持久化.md) | HashMap 与 ConcurrentHashMap；JVM 类加载与双亲委派；InnoDB B+ 树与回表 / 覆盖索引；Redis RDB / AOF / 混合持久化 |
| 2026-12-24 | 第 8 周第 2 天 | [2026-12-24-第8周第2天-并发锁与volatile-自动配置-分布式锁-消息可靠与幂等.md](./2026-12-24-第8周第2天-并发锁与volatile-自动配置-分布式锁-消息可靠与幂等.md) | synchronized / ReentrantLock 与 volatile；Spring Boot 自动配置；Redis 分布式锁；MQ 消息不丢与幂等 |
| 2026-12-25 | 第 8 周第 3 天 | [2026-12-25-第8周第3天-重载重写-ACID-IO多路复用-容器与虚拟机.md](./2026-12-25-第8周第3天-重载重写-ACID-IO多路复用-容器与虚拟机.md) | 重载与重写及动态绑定；事务 ACID 与 undo / redo / 隔离；I/O 多路复用与 select / poll / epoll；Docker 容器与虚拟机 |
| 2026-12-26 | 第 8 周第 4 天 | [2026-12-26-第8周第4天-反射-NULL-地址栏到页面-进程与线程.md](./2026-12-26-第8周第4天-反射-NULL-地址栏到页面-进程与线程.md) | Java 反射；MySQL 的 NULL 与 `= NULL`、`COUNT`、`NOT IN`；从地址栏输入网址到页面显示；进程与线程 |
| 2026-12-27 | 第 8 周第 5 天 | [2026-12-27-第8周第5天-值传递-三大范式-scoped-管道与重定向.md](./2026-12-27-第8周第5天-值传递-三大范式-scoped-管道与重定向.md) | Java 值传递与引用传递；MySQL 三大范式与反范式；Vue3 scoped 样式隔离与 :deep()；Linux 标准输入输出、管道与重定向 |
| 2026-12-28 | 第 8 周第 6 天 | [2026-12-28-第8周第6天-浅拷贝深拷贝-InnoDB与MyISAM-响应式解构-Bean与Component.md](./2026-12-28-第8周第6天-浅拷贝深拷贝-InnoDB与MyISAM-响应式解构-Bean与Component.md) | 浅拷贝与深拷贝；InnoDB 与 MyISAM；Vue3 解构丢失响应式与 toRef / toRefs；@Bean 与 @Component |
| 2026-12-29 | 第 8 周第 7 天 | [2026-12-29-第8周第7天-ArrayList扩容-UNION-Suspense-缓存预热.md](./2026-12-29-第8周第7天-ArrayList扩容-UNION-Suspense-缓存预热.md) | ArrayList 扩容机制与初始容量；UNION 与 UNION ALL；Vue3 Suspense 与异步依赖；Redis 缓存预热 |
| 2026-12-30 | 第 9 周第 1 天 | [2026-12-30-第9周第1天-Stream-唯一索引-事件修饰符-启动流程.md](./2026-12-30-第9周第1天-Stream-唯一索引-事件修饰符-启动流程.md) | Java Stream 的惰性求值与中间/终止操作；唯一索引与普通索引及 NULL；Vue3 事件修饰符；Spring Boot 启动流程 |
| 2026-12-31 | 第 9 周第 2 天 | [2026-12-31-第9周第2天-Comparable与Comparator-EXISTS与IN-params与query-exec与attach.md](./2026-12-31-第9周第2天-Comparable与Comparator-EXISTS与IN-params与query-exec与attach.md) | Comparable 与 Comparator；EXISTS 与 IN、NOT IN 与 NULL；Vue Router 的 params 与 query；docker exec 与 docker attach |
| 2027-01-01 | 第 9 周第 3 天 | [2027-01-01-第9周第3天-枚举与枚举单例-前缀索引-Transition-resultMap.md](./2027-01-01-第9周第3天-枚举与枚举单例-前缀索引-Transition-resultMap.md) | 枚举与枚举单例；MySQL 前缀索引；Vue3 Transition 与 TransitionGroup；MyBatis resultType 与 resultMap |
| 2027-01-02 | 第 9 周第 4 天 | [2027-01-02-第9周第4天-HashSet-索引合并-透传属性-正反向代理.md](./2027-01-02-第9周第4天-HashSet-索引合并-透传属性-正反向代理.md) | HashSet、LinkedHashSet 与 TreeSet；MySQL 索引合并；Vue3 透传属性与 inheritAttrs；正向代理与反向代理 |

后续新的一天会按 `YYYY-MM-DD-第X周第Y天-主题.md` 追加，并更新本表。
