# 2026-12-16 第 7 周第 1 天：阻塞队列、WHERE 与 HAVING、模板引用、自定义注解

今天是 **12 月 16 日，第 7 周第 1 天**。从 11 月 4 日开始的四周冲刺已经在 12 月 1 日收束，之后改为综合错题与高频题轮换：从 Java、JVM、MySQL、Redis、Spring、Vue、Linux、Docker 这些已经铺过的方向里，抽出还没有单独讲透、但面试里很常见的题，并避开最近两天刚讲过的原题。前两天的题目是：12 月 14 日的接口与抽象类、`CHAR` 与 `VARCHAR`、Bitmap 与 HyperLogLog、Vue3 `Teleport`；12 月 15 日的 `LinkedHashMap` 与 LRU、`ReentrantReadWriteLock` 读写锁、`LEFT JOIN` 的 `ON` 与 `WHERE`、Linux 日志排查。今天四道题换成：

1. **Java 并发：阻塞队列（`BlockingQueue`）是什么？为什么生产者和消费者之间需要它？`put` / `take`、`offer` / `poll`、`add` / `remove` 这三组方法有什么区别？`ArrayBlockingQueue` 和 `LinkedBlockingQueue` 怎么选？它和线程池的任务队列有什么关系？** 第 1 周讲过线程池的参数，其中有一个「工作队列」，今天把它单独讲清楚。
2. **MySQL：`WHERE` 和 `HAVING` 有什么区别？为什么聚合函数（比如 `COUNT(*)`）不能写在 `WHERE` 里？为什么 `SELECT` 里起的别名在 `HAVING` 里能用、在 `WHERE` 里却报错？** 第 6 周讲过 `COUNT`、`ORDER BY` 和 `LEFT JOIN` 的条件位置，今天讲分组统计里最容易写错的过滤位置。
3. **Vue3：模板引用（template ref）是什么？怎么在组合式 API 里拿到一个 DOM 元素？为什么在 `setup` 里拿到的是 `null`？父组件用模板引用拿到子组件时，为什么调不到子组件里的方法（`defineExpose`）？** 第 1 周讲过 `nextTick`，第 5 周讲过 `<script setup>`，今天把「拿到页面上的元素或子组件」这件事讲清楚。
4. **Java / Spring：注解（Annotation）是什么？自定义注解怎么写？`@Retention` 的 `SOURCE`、`CLASS`、`RUNTIME` 有什么区别？为什么有的注解运行时读不到？Spring 是怎么根据自定义注解做操作日志这类功能的？** 第 2 周讲过 AOP（面向切面编程）和动态代理，今天讲注解本身，以及它怎样和 AOP 配合。

以下案例都是**教学示例**，用来理解问题，不是核实过的事故，也不要直接当作自己的项目经历。文中标出「实际运行输出」的结果，来自在测试环境（JDK 21、MariaDB 11.8、Vue 3.5）里真实执行的代码和 SQL；其余过程描述是为了讲清原理。

### 1. Java 并发：阻塞队列（`BlockingQueue`）是什么？为什么生产者和消费者之间需要它？`put` / `take`、`offer` / `poll`、`add` / `remove` 这三组方法有什么区别？`ArrayBlockingQueue` 和 `LinkedBlockingQueue` 怎么选？它和线程池的任务队列有什么关系？

**这是什么**

先把几个词讲清楚：

- **队列**（Queue）：一种「先进先出」的数据结构。先进先出的意思是：先放进去的元素，先被取出来。就像排队买票，先排的人先买到。放元素的一端叫**队尾**，取元素的一端叫**队头**。
- **线程**（Thread）：程序里一条独立的执行路线。一个 Java 程序可以有多条线程同时做事。
- **生产者**和**消费者**：生产者是「往队列里放数据」的线程，消费者是「从队列里取数据」的线程。比如一个线程收到用户的导出请求，把任务放进队列；另一个线程从队列里取出任务去生成文件。
- **阻塞**（block）：线程暂时停下来等，直到某个条件满足才继续往下执行。阻塞期间线程不会占着 CPU 反复检查，而是被挂起，等条件满足时再被唤醒。
- **阻塞队列**（`BlockingQueue`）：一种队列接口。它在普通队列的基础上多了「阻塞」能力：
  - 队列**满**的时候，想放元素的线程可以等，等到有人取走一个元素、腾出空位；
  - 队列**空**的时候，想取元素的线程可以等，等到有人放进一个元素。

**为什么需要它**

如果生产者和消费者直接共用一个普通队列（比如 `LinkedList` 或 `ArrayDeque`），会遇到三个问题：

1. **线程安全**：普通队列没有考虑多个线程同时操作。两个线程同时往里放，或者一个放一个取，可能把内部结构改乱，导致数据丢失或报错。
2. **队列满了怎么办**：有容量上限的队列满了以后再放，要么抛异常，要么返回失败。调用方要自己写循环重试，很容易写成「一直循环检查」，白白占用 CPU。
3. **队列空了怎么办**：消费者发现队列是空的，只能过一会儿再来看。如果每次都「睡 100 毫秒再看」，新任务来了可能要多等一会儿，没有任务时也在反复检查。

阻塞队列把这三件事都处理好了：它自己保证线程安全；满了可以让生产者等；空了可以让消费者等。有新元素进来或有空位出来时，等待的线程会被唤醒。这就是常说的**生产者-消费者模式**：生产者只管放，消费者只管取，中间用阻塞队列衔接，双方速度不一致时由队列缓冲。

**简明回答**

- `BlockingQueue` 是 `java.util.concurrent` 包里的接口，是线程安全的队列，支持在队列满或空时阻塞等待。
- 它对「放」和「取」各提供了几种不同的处理方式：

| 操作 | 抛异常 | 返回特殊值 | 一直阻塞 | 最多等一段时间 |
| --- | --- | --- | --- | --- |
| 放入 | `add(e)`：满了抛 `IllegalStateException` | `offer(e)`：满了返回 `false` | `put(e)`：满了就等 | `offer(e, 时间, 单位)`：等一段时间，还满就返回 `false` |
| 取出 | `remove()`：空了抛 `NoSuchElementException` | `poll()`：空了返回 `null` | `take()`：空了就等 | `poll(时间, 单位)`：等一段时间，还空就返回 `null` |
| 查看队头但不取出 | `element()`：空了抛异常 | `peek()`：空了返回 `null` | 没有 | 没有 |

- 常见实现：
  - `ArrayBlockingQueue`：**数组**实现，**必须指定容量**，有界。
  - `LinkedBlockingQueue`：**链表**实现，可以指定容量；不指定时容量是 `Integer.MAX_VALUE`（约 21 亿），通常当作**无界**队列看待。
  - 还有 `SynchronousQueue`（不存储元素，放入和取出必须直接交接）、`PriorityBlockingQueue`（按优先级取出）、`DelayQueue`（元素到期后才能取出）等。
- 和线程池的关系：`ThreadPoolExecutor` 的工作队列就是一个 `BlockingQueue`。核心线程都忙时，新任务先放进这个队列。队列的类型和容量，会影响任务是排队、开新线程，还是被拒绝。

**延伸：一段实际运行过的代码**

下面这段代码在测试环境用 JDK 21 实际运行过。

输入：创建一个容量为 2 的 `ArrayBlockingQueue`，依次尝试放入 `a`、`b`、`c`，再取出；另外创建一个空的 `LinkedBlockingQueue`，让一个生产者线程在 500 毫秒后放入一个订单号，主线程用 `take()` 等待。

执行顺序：

1. `add("a")` 和 `offer("b")` 都能放进去，队列变成 `[a, b]`，已经满了。
2. 再放 `c`：`add` 抛出异常；不带超时的 `offer` 返回 `false`；带 300 毫秒超时的 `offer` 等了 300 毫秒，仍然没有空位，返回 `false`。
3. `poll()` 和 `take()` 依次取出 `a` 和 `b`，队列变空。
4. 队列空时，`poll()` 直接返回 `null`；带超时的 `poll` 等 300 毫秒后返回 `null`。
5. 主线程对空的 `LinkedBlockingQueue` 调用 `take()`，一直等到生产者放入「订单-1001」才返回。

```java
import java.util.concurrent.*;

public class Bq {
  public static void main(String[] args) throws Exception {
    BlockingQueue<String> q = new ArrayBlockingQueue<>(2);
    System.out.println("add a: " + q.add("a"));
    System.out.println("offer b: " + q.offer("b"));
    try {
      q.add("c");
    } catch (IllegalStateException e) {
      System.out.println("add c 抛异常: " + e);
    }
    System.out.println("offer c: " + q.offer("c"));
    System.out.println("offer c 等待 300ms: " + q.offer("c", 300, TimeUnit.MILLISECONDS));
    System.out.println("队列内容: " + q);
    System.out.println("poll: " + q.poll());
    System.out.println("take: " + q.take());
    System.out.println("poll 空队列: " + q.poll());
    System.out.println("poll 空队列等待 300ms: " + q.poll(300, TimeUnit.MILLISECONDS));

    BlockingQueue<String> pq = new LinkedBlockingQueue<>();
    Thread producer = new Thread(() -> {
      try {
        Thread.sleep(500);
        pq.put("订单-1001");
      } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
      }
    }, "producer");
    producer.start();
    String got = pq.take();
    System.out.println("take 等到: " + got);

    LinkedBlockingQueue<Integer> unbounded = new LinkedBlockingQueue<>();
    System.out.println("new LinkedBlockingQueue() 容量: "
        + (unbounded.remainingCapacity() == Integer.MAX_VALUE
            ? "Integer.MAX_VALUE" : unbounded.remainingCapacity()));
    LinkedBlockingQueue<Integer> bounded = new LinkedBlockingQueue<>(100);
    System.out.println("new LinkedBlockingQueue(100) 容量: "
        + (bounded.size() + bounded.remainingCapacity()));
  }
}
```

关键行说明：

- `new ArrayBlockingQueue<>(2)`：容量固定为 2，放满两个就不能再放。
- `q.add("c")`：满了会抛 `IllegalStateException`，所以用 `try/catch` 接住。
- `q.offer("c", 300, TimeUnit.MILLISECONDS)`：最多等 300 毫秒。
- `pq.take()`：队列为空时阻塞，直到生产者放入元素。
- `remainingCapacity()`：还能再放多少个元素。无参构造的 `LinkedBlockingQueue` 返回 `Integer.MAX_VALUE`。

实际运行输出：

```
add a: true
offer b: true
add c 抛异常: java.lang.IllegalStateException: Queue full
offer c: false
offer c 等待 300ms: false
队列内容: [a, b]
poll: a
take: b
poll 空队列: null
poll 空队列等待 300ms: null
take 等到: 订单-1001
new LinkedBlockingQueue() 容量: Integer.MAX_VALUE
new LinkedBlockingQueue(100) 容量: 100
```

输出说明：

- 同一个「队列满了放不进去」，三种方法表现不同：`add` 抛异常，`offer` 返回 `false`，带超时的 `offer` 先等一会儿再返回 `false`。
- 队列空时，`poll` 返回 `null`，而 `take` 会一直等。
- `LinkedBlockingQueue` 不写容量时，容量大到约 21 亿，实际使用中几乎不会满。

**延伸：阻塞是怎么实现的**

以 `ArrayBlockingQueue` 为例，它内部大致有三样东西：

1. 一个**数组**，用来存元素，长度就是容量。
2. 一把**锁**（`ReentrantLock`，第 1 周讲过的可重入锁），保证同一时刻只有一个线程在修改队列。
3. 两个**条件队列**（`Condition`）。条件队列可以理解为「在某个条件上等待的线程名单」：
   - `notFull`：队列满时，想放元素的线程在这里等；
   - `notEmpty`：队列空时，想取元素的线程在这里等。

放入的过程：

1. 线程先拿到锁。
2. 如果队列满了，就调用 `notFull.await()`，释放锁并进入等待。
3. 有消费者取走一个元素后，会调用 `notFull.signal()`，唤醒一个在 `notFull` 上等待的线程。
4. 被唤醒的线程重新拿到锁，把元素放进去，然后调用 `notEmpty.signal()`，告诉可能在等待的消费者「现在有元素了」。
5. 释放锁。

取出的过程正好相反：空了就在 `notEmpty` 上等，取走元素后唤醒在 `notFull` 上等的生产者。

`put`、`take` 在等待时可以被**中断**（别的线程调用这个线程的 `interrupt()`），这时会抛出 `InterruptedException`。所以这两个方法的声明里有 `throws InterruptedException`，调用时要处理。常见写法是在 `catch` 里调用 `Thread.currentThread().interrupt()`，把中断标记恢复，让上层知道这个线程被中断过。

**延伸：`ArrayBlockingQueue` 和 `LinkedBlockingQueue` 的对比**

- **底层结构**：`ArrayBlockingQueue` 用数组，创建时就把数组分配好；`LinkedBlockingQueue` 用链表节点，每放一个元素新建一个节点，取走后节点可以被回收。
- **是否有界**：`ArrayBlockingQueue` 必须指定容量；`LinkedBlockingQueue` 可以指定，也可以不指定。
- **锁的数量**：`ArrayBlockingQueue` 内部只有一把锁，放入和取出都要拿这把锁；`LinkedBlockingQueue` 内部有两把锁，一把管放入（`putLock`），一把管取出（`takeLock`），所以生产者和消费者在很多情况下可以同时进行，并发度通常更好。
- **内存行为**：`LinkedBlockingQueue` 频繁入队出队会产生较多节点对象，增加垃圾回收的负担；`ArrayBlockingQueue` 的数组是固定的，没有这种节点开销。
- **公平性**：`ArrayBlockingQueue` 可以在构造时选择是否公平。公平的意思是等待最久的线程先拿到机会。公平模式更有序，但吞吐量通常更低。

选择时的一般思路：

- 需要**明确限制队列长度**、防止任务无限堆积时，两者都可以，只要指定容量。
- 生产者和消费者都很多、希望并发度高时，`LinkedBlockingQueue` 通常更合适。
- 不管用哪一个，都要明确它是有界还是无界，这一点对线程池尤其重要。

**延伸：和线程池任务队列的关系**

第 1 周讲过 `ThreadPoolExecutor` 的参数：核心线程数、最大线程数、空闲存活时间、工作队列、线程工厂、拒绝策略。任务提交后的顺序是：

1. 当前线程数小于核心线程数时，新建核心线程执行任务。
2. 核心线程都在忙时，把任务放进工作队列排队。
3. 工作队列也满了，并且当前线程数小于最大线程数时，新建非核心线程执行任务。
4. 线程数达到最大线程数，队列也满了，执行拒绝策略。

所以工作队列的选择会直接影响行为：

- 如果用**无界队列**，比如 `Executors.newFixedThreadPool` 默认的 `LinkedBlockingQueue`，第 2 步几乎总能成功，队列一直能放进去。结果是：线程数不会超过核心线程数，最大线程数基本用不上；任务来得比处理得快时，队列会一直增长，占用越来越多内存。
- 如果用**有界队列**，比如指定了容量的 `ArrayBlockingQueue`，队列满了才会进入第 3 步开新线程；线程也到上限后才拒绝。这样内存占用有上限，但要设计好拒绝之后怎么办，比如记录日志、返回「系统繁忙」、让调用方稍后重试。
- `ThreadPoolExecutor` 往队列里放任务时，用的是**不阻塞的** `offer(task)`。放不进去就返回 `false`，线程池据此决定是开新线程还是拒绝，而不会让提交任务的线程卡在 `put` 上等。

**边界**

- **阻塞队列不是消息队列中间件**：它的数据在当前 Java 进程的内存里。进程重启后，队列里的任务会丢失；多个应用实例之间也不共享。需要跨服务、需要持久化的场景，通常用 RabbitMQ、Kafka 这类消息队列。
- **`null` 不能放入**：阻塞队列不允许放 `null`，因为 `poll` 用 `null` 表示「没有取到元素」。放入 `null` 会抛 `NullPointerException`。
- **`take` 可能一直等下去**：如果永远没有生产者放元素，消费者会一直阻塞。需要在合适的时候中断消费者线程，或者用带超时的 `poll`。
- **先检查再操作不是原子的**：比如先用 `remainingCapacity()` 判断还有空位，再 `offer`，两步之间别的线程可能已经把队列放满。应该直接根据 `offer` 的返回值判断。
- **容量不是越大越好**：有界队列容量太小，容易频繁触发拒绝或阻塞；太大，任务堆积时等待时间会变长，内存占用也更大。

**教学示例：导出任务越积越多，最后内存不足**

一个教学示例是：后台管理系统提供「导出订单」功能。用户点导出后，接口不直接生成文件，而是把导出任务交给一个线程池，由后台线程生成 Excel。

发生过程：

1. 开发时为了省事，用 `Executors.newFixedThreadPool(4)` 创建线程池。它内部使用的是无参构造的 `LinkedBlockingQueue`，容量约为 21 亿，相当于无界。
2. 平时导出请求不多，4 个线程能处理过来，没有发现问题。
3. 月底很多运营人员同时导出大量订单，每个导出任务都要查询大量数据，处理很慢。
4. 4 个线程忙不过来，新任务不断进入队列排队。因为队列无界，任务不会被拒绝，接口每次都很快返回「已提交」。
5. 队列里堆积的任务越来越多，每个任务对象还带着查询条件等数据，内存占用持续上升。
6. 最后应用出现内存不足（`OutOfMemoryError`），或者频繁垃圾回收导致整个服务变慢。另外，排在后面的导出任务要等很久，用户以为导出失败，又重复提交，进一步加重堆积。

处理思路：

1. 改用手动创建的 `ThreadPoolExecutor`，使用**有界**队列，比如指定容量的 `ArrayBlockingQueue` 或 `LinkedBlockingQueue`，让堆积有上限。
2. 设计拒绝策略：队列满且线程到上限时，记录日志，并把导出记录标记为「排队已满，请稍后再试」，而不是静默丢弃。
3. 给导出任务建立记录表，记录状态（排队中、生成中、已完成、失败），用户可以查看进度，避免重复提交。
4. 监控队列长度和线程池状态，堆积到一定程度时告警。
5. 如果导出量很大、需要多个实例共同处理，并且要求重启不丢任务，可以考虑把任务放到数据库或消息队列里，而不是只放在单个进程的内存队列中。

这个示例说明：阻塞队列能解决线程之间的交接和等待问题，但队列是否有界、满了怎么办，必须在设计时明确。

**两年经验口径**

> 阻塞队列是线程安全的队列，支持在队列满时让生产者等待、队列空时让消费者等待，常用来做生产者-消费者模式。它的方法分几类：`add`、`remove` 失败时抛异常；`offer`、`poll` 失败时返回 `false` 或 `null`；`put`、`take` 会一直阻塞；带超时的 `offer`、`poll` 最多等一段时间。`ArrayBlockingQueue` 基于数组，必须指定容量，内部一把锁；`LinkedBlockingQueue` 基于链表，不指定容量时相当于无界，内部放入和取出各有一把锁。线程池的工作队列就是阻塞队列，线程池放任务用的是不阻塞的 `offer`。用无界队列时，任务会先排队，线程数通常不会超过核心线程数，堆积多了可能内存不足，所以生产上我会明确队列容量，并配合拒绝策略和监控。阻塞队列只在当前进程内存里，重启会丢，不能替代消息队列中间件。

### 2. MySQL：`WHERE` 和 `HAVING` 有什么区别？为什么聚合函数（比如 `COUNT(*)`）不能写在 `WHERE` 里？为什么 `SELECT` 里起的别名在 `HAVING` 里能用、在 `WHERE` 里却报错？

**这是什么**

先把几个词讲清楚：

- **过滤**：从很多行数据里，只留下满足条件的行。比如「只看已支付的订单」。
- **`WHERE`**：写在 `FROM` 后面的过滤条件，针对的是**表里的每一行**。不满足条件的行，不会进入后面的步骤。
- **分组**（`GROUP BY`）：把某些列值相同的行归成一组。比如 `GROUP BY user_id`，就是把同一个用户的订单归到一组。
- **聚合函数**（aggregate function）：对一组行计算出一个结果的函数，比如 `COUNT(*)` 统计行数、`SUM(amount)` 求和、`AVG(amount)` 求平均、`MAX` / `MIN` 求最大最小值。聚合的意思是「把多个值合成一个值」。
- **`HAVING`**：写在 `GROUP BY` 后面的过滤条件，针对的是**分组之后的每一组**。它可以使用聚合函数的结果。

**为什么需要区分**

查询「每个用户的订单数」时，过程分两步：

1. 先从订单表里拿到订单行，可能还要先去掉不关心的订单，比如已取消的订单。
2. 再按用户分组，统计每组有多少行，可能还要只保留「订单数大于等于 2」的用户。

第 1 步的条件针对单行，用 `WHERE`；第 2 步的条件针对一组的统计结果，用 `HAVING`。如果把「订单数大于等于 2」写进 `WHERE`，数据库在逐行检查时还没有分组，也不知道这一组有多少行，所以无法计算 `COUNT(*)`。

**简明回答**

- `WHERE` 在**分组之前**过滤行，条件里**不能**使用聚合函数。
- `HAVING` 在**分组之后**过滤组，条件里**可以**使用聚合函数。
- 一条 SQL 可以同时有 `WHERE` 和 `HAVING`：先用 `WHERE` 去掉不需要的行，再分组统计，最后用 `HAVING` 去掉不满足统计条件的组。
- 在 MySQL 里，`SELECT` 中定义的别名可以在 `HAVING` 中使用，但不能在 `WHERE` 中使用。
- 能在分组前判断的条件，优先写在 `WHERE` 里，这样参与分组的行更少。针对统计结果的条件，写在 `HAVING` 里。

**延伸：一条查询的执行顺序**

写 SQL 时，顺序是：

```sql
SELECT ... FROM ... WHERE ... GROUP BY ... HAVING ... ORDER BY ... LIMIT ...
```

但数据库在逻辑上处理的顺序不是这样。可以按下面的顺序理解：

1. `FROM`：确定从哪张表取数据。
2. `WHERE`：逐行过滤。
3. `GROUP BY`：把剩下的行分组。
4. 计算聚合函数：对每一组计算 `COUNT`、`SUM` 等。
5. `HAVING`：对分组结果过滤。
6. `SELECT`：确定要输出哪些列和表达式，包括起别名。
7. `ORDER BY`：排序。
8. `LIMIT`：截取部分结果。

这是**逻辑顺序**，用来理解各个子句能看到什么。数据库实际执行时可能做优化，比如调整顺序、使用索引，但结果要和这个逻辑一致。

由此可以解释几个现象：

- `WHERE` 在分组之前执行，那时还没有「一组」，所以不能用聚合函数。
- `HAVING` 在分组和聚合之后执行，所以可以用聚合函数。
- `WHERE` 在 `SELECT` 之前执行，那时别名还没有产生，所以不能用 `SELECT` 里的别名。
- `HAVING` 在 MySQL 中允许引用 `SELECT` 的别名，这是 MySQL 的扩展行为。标准 SQL 里 `HAVING` 也不能使用 `SELECT` 别名，换到别的数据库时要注意。
- `ORDER BY` 在 `SELECT` 之后，所以通常可以使用别名。

**延伸：用实际数据看差别**

下面的 SQL 在测试环境用 MariaDB 11.8 实际执行过。

建表和数据：

```sql
create table orders(
  id int primary key,
  user_id int,
  status varchar(20),
  amount decimal(10,2),
  created_at date
);

insert into orders values
(1,101,'PAID',100,'2026-12-01'),
(2,101,'PAID',250,'2026-12-02'),
(3,101,'CANCELLED',80,'2026-12-03'),
(4,102,'PAID',60,'2026-12-02'),
(5,103,'PAID',300,'2026-12-04'),
(6,103,'PAID',150,'2026-12-05'),
(7,103,'PAID',90,'2026-12-05'),
(8,104,'CANCELLED',500,'2026-12-06');
```

数据含义：

- 用户 101 有 3 笔订单，其中 2 笔已支付、1 笔已取消。
- 用户 102 有 1 笔已支付订单。
- 用户 103 有 3 笔已支付订单。
- 用户 104 只有 1 笔已取消订单。

**第一步：用 `WHERE` 先过滤已支付订单，再按用户分组**

```sql
select user_id, count(*) as cnt, sum(amount) as total
from orders
where status = 'PAID'
group by user_id
order by user_id;
```

执行顺序：先去掉 `status` 不是 `PAID` 的行（第 3 行和第 8 行），再按 `user_id` 分组统计。

实际运行输出：

```
user_id  cnt  total
101      2    350.00
102      1    60.00
103      3    540.00
```

用户 104 没有已支付订单，所以没有出现。

**第二步：再加上 `HAVING`，只保留已支付订单数大于等于 2 的用户**

```sql
select user_id, count(*) as cnt, sum(amount) as total
from orders
where status = 'PAID'
group by user_id
having count(*) >= 2
order by user_id;
```

执行顺序：`WHERE` 先只留下已支付订单；分组统计后，`HAVING` 再去掉 `cnt` 小于 2 的组，也就是用户 102。

实际运行输出：

```
user_id  cnt  total
101      2    350.00
103      3    540.00
```

**第三步：把聚合条件写进 `WHERE`**

```sql
select user_id, count(*) as cnt
from orders
where count(*) >= 2
group by user_id;
```

实际运行输出：

```
ERROR 1111 (HY000): Invalid use of group function
```

错误意思是「分组函数使用不当」。`WHERE` 逐行判断时，`count(*)` 还没有结果。

**第四步：别名在 `WHERE` 和 `HAVING` 里的区别**

```sql
select user_id, amount * 2 as twice
from orders
where twice > 100;
```

实际运行输出：

```
ERROR 1054 (42S22): Unknown column 'twice' in 'WHERE'
```

```sql
select user_id, sum(amount) as total
from orders
group by user_id
having total > 200
order by user_id;
```

实际运行输出：

```
user_id  total
101      430.00
103      540.00
104      500.00
```

这里没有用 `WHERE` 过滤状态，所以统计的是全部订单金额。用户 101 的总额是 100 + 250 + 80 = 430；用户 104 的已取消订单金额是 500，也大于 200。`having total > 200` 使用了 `SELECT` 里的别名 `total`，在 MariaDB 中可以执行。

**第五步：没有 `GROUP BY` 时的 `HAVING`**

```sql
select count(*) as cnt from orders having cnt > 3;
select count(*) as cnt from orders having cnt > 30;
```

实际运行输出：第一条返回 `cnt` 为 8；第二条没有返回任何行。

没有 `GROUP BY` 时，整个结果被当作一组。`HAVING` 条件成立就输出这一组，不成立就不输出。

**延伸：分组后过滤某一列的值**

有人想在分组后按 `status` 过滤，写成：

```sql
select user_id, count(*) from orders group by user_id having status = 'PAID';
```

在这次测试环境中，实际运行输出是：

```
ERROR 1054 (42S22): Unknown column 'status' in 'HAVING'
```

这条 SQL 的 `SELECT` 里没有 `status`，分组后 `status` 不是可以直接确定的列，所以报找不到列。如果把 `status` 也写进 `SELECT`，在没有开启 `ONLY_FULL_GROUP_BY` 的环境里，这条查询可能不报错，但每组的 `status` 只是这一组里的某一行，结果并不可靠。下面的教学示例会看到这种情况。

如果需求是「统计每个用户的全部订单数和已支付订单数，只保留已支付订单数大于等于 2 的用户」，可以在聚合函数里做条件统计：

```sql
select user_id,
       count(*) as all_cnt,
       sum(case when status = 'PAID' then 1 else 0 end) as paid_cnt
from orders
group by user_id
having paid_cnt >= 2
order by user_id;
```

`case when ... then 1 else 0 end` 的意思是：这一行已支付就记 1，否则记 0，再用 `sum` 把这些 1 和 0 加起来，得到已支付订单数。

实际运行输出：

```
user_id  all_cnt  paid_cnt
101      3        2
103      3        3
```

**对比**

| 对比点 | `WHERE` | `HAVING` |
| --- | --- | --- |
| 过滤对象 | 分组前的每一行 | 分组后的每一组 |
| 能否使用聚合函数 | 不能 | 能 |
| 能否使用 `SELECT` 别名（MySQL） | 不能 | 能 |
| 是否必须配合 `GROUP BY` | 不需要 | 通常配合 `GROUP BY`，没有分组时把整个结果当一组 |
| 适合的条件 | 状态、时间、用户编号等单行条件 | 订单数、总金额等统计结果条件 |

**边界**

- **不要把行条件挪到 `HAVING`**：比如 `status = 'PAID'` 是单行条件，应该写在 `WHERE`。写在 `HAVING` 里不仅可能报错，即使能执行，也会先对更多行分组，再过滤，通常更浪费。
- **MySQL 对别名和分组的规则受 `sql_mode` 影响**：比如 `ONLY_FULL_GROUP_BY` 开启时，`SELECT` 里出现既没有分组、也没有聚合的列会报错。本次测试环境的 `sql_mode` 没有包含 `ONLY_FULL_GROUP_BY`，所以 `select user_id, status, count(*) from orders group by user_id` 能执行，但每个用户显示的 `status` 只是这一组里的某一行，不能当作确定结果。不同环境要先确认 `sql_mode`。
- **`HAVING` 里的聚合不一定能用索引直接过滤**：`HAVING` 是在分组统计之后判断的。如果统计本身要扫描很多行，`HAVING` 不能减少前面扫描的行数。能提前过滤的条件应放在 `WHERE`。
- **`NULL` 的比较**：`WHERE status = NULL` 不会匹配任何行，判断空值要用 `IS NULL`。分组时，`NULL` 会被归为同一组。这和 `HAVING` 本身无关，但写统计条件时容易一起出错。

**教学示例：运营报表把状态条件写进 `HAVING`，漏掉了有已取消订单的用户**

一个教学示例是：运营后台需要一张报表，列出「已支付订单数大于等于 2 的用户」，并显示这些用户的已支付订单数。

发生过程：

1. 开发者先写出按用户统计已支付订单的 SQL，用 `where status = 'PAID'` 过滤，再 `group by user_id`，结果正确。
2. 加上「订单数大于等于 2」时，开发者把条件写进了 `WHERE`：`where status = 'PAID' and count(*) >= 2`。执行时报错 `Invalid use of group function`。
3. 为了绕过报错，开发者去掉 `WHERE`，改成 `select user_id, status, count(*) from orders group by user_id having status = 'PAID' and count(*) >= 2`。在这次测试环境（没有开启 `ONLY_FULL_GROUP_BY`）里，这条 SQL 不报错，但每组显示的 `status` 只是这一组里的某一行，`count(*)` 统计的也是全部订单，不是已支付订单。
4. 在原有数据上，用户 101 这一组显示的 `status` 恰好是 `PAID`，结果看起来没问题。后来又有一个用户 105，他的第一笔订单是已取消，之后有 2 笔已支付。按用户分组后，这一组显示的 `status` 是 `CANCELLED`。
5. 报表执行后，用户 105 被 `having status = 'PAID'` 过滤掉了，尽管他有 2 笔已支付订单。运营发现少了一个满足条件的用户。

这一步在测试环境实际执行过。加入用户 105 的 3 笔订单后：

```sql
select user_id, status, count(*) as cnt
from orders
group by user_id
having status = 'PAID';
```

实际运行输出：

```
user_id  status  cnt
101      PAID    3
102      PAID    1
103      PAID    3
```

用户 105 没有出现。如果不加 `HAVING`，用户 105 这一组显示的是 `CANCELLED`，订单数是 3。

处理思路：

1. 明确两类条件：`status = 'PAID'` 是单行条件，放在 `WHERE`；`count(*) >= 2` 是分组后的统计条件，放在 `HAVING`。
2. 正确写法是：`where status = 'PAID' group by user_id having count(*) >= 2`。
3. 如果还要同时显示全部订单数和已支付订单数，就不要在 `WHERE` 里去掉已取消订单，而是用 `sum(case when status = 'PAID' then 1 else 0 end)` 统计已支付数量，再在 `HAVING` 里判断。
4. 用几组已知数据核对结果，特别是「既有已支付又有已取消订单」的用户，确认报表不会因为组里某一行的状态而漏掉用户。
5. 检查目标环境的 `sql_mode`。开启 `ONLY_FULL_GROUP_BY` 时，`SELECT` 里出现没有分组也没有聚合的 `status` 会直接报错，这类写法更容易在测试阶段暴露；没有开启时，它可能不报错，却给出错误结果。

这个示例说明：`WHERE` 和 `HAVING` 的区别不只是语法位置，而是过滤发生在分组之前还是之后。条件放错位置，轻则报错，重则得到看似正常、实际错误的统计结果。

**两年经验口径**

> `WHERE` 在分组前过滤行，不能使用聚合函数；`HAVING` 在分组后过滤组，可以使用聚合函数。常见写法是先用 `WHERE` 过滤状态、时间这类行条件，再 `GROUP BY`，最后用 `HAVING` 过滤订单数、总金额这类统计结果。按逻辑执行顺序，`WHERE` 在 `SELECT` 之前，所以不能用 `SELECT` 的别名；MySQL 允许 `HAVING` 使用别名，这是 MySQL 的扩展。单行条件不要放到 `HAVING` 里。分组后如果要按某一列的状态做统计，我会用 `sum(case when ...)` 这类条件聚合，而不是在 `HAVING` 里直接比较未分组的列。上线前会用已知数据核对统计结果，并确认 `sql_mode` 是否开启 `ONLY_FULL_GROUP_BY`。

### 3. Vue3：模板引用（template ref）是什么？怎么在组合式 API 里拿到一个 DOM 元素？为什么在 `setup` 里拿到的是 `null`？父组件用模板引用拿到子组件时，为什么调不到子组件里的方法（`defineExpose`）？

**这是什么**

先把几个词讲清楚：

- **模板**（template）：Vue 组件里描述页面结构的部分，写法和 HTML 很像，比如 `<input>`、`<button>`。
- **DOM 元素**：浏览器根据页面结构生成的对象。比如模板里的一个 `<input>`，渲染后对应浏览器里的一个输入框对象。拿到这个对象后，可以调用它的方法，比如 `focus()` 让输入框获得光标。
- **`ref()`**：Vue3 组合式 API 里创建响应式数据的函数。它返回一个对象，真正的值放在 `.value` 里。响应式的意思是：值变了，用到它的地方会自动更新。
- **模板引用**（template ref）：在模板的元素或组件上写 `ref="某个名字"`，再在脚本里声明一个同名的 `ref()`。Vue 渲染完成后，会把对应的 DOM 元素或组件实例放进这个 `ref` 的 `.value` 里。
- **`setup`**：组合式 API 中组件初始化时执行的函数。`<script setup>` 是它的简写形式，里面声明的变量会自动暴露给模板。
- **挂载**（mount）：Vue 把组件渲染到页面上的过程。挂载完成后，页面上才有对应的 DOM 元素。
- **`onMounted`**：一个生命周期钩子。生命周期指组件从创建、挂载到卸载的各个阶段。`onMounted` 里的代码在组件挂载完成后执行。

注意：模板里的 `ref="inputRef"` 和脚本里的 `ref()` 名字相同，但作用不同。前者是一个标记，告诉 Vue「把这个元素交给名叫 inputRef 的变量」；后者是创建响应式变量的函数。

**为什么需要它**

Vue 的主要写法是**声明式**的：你描述「数据是什么样，页面就显示什么样」，Vue 负责更新页面。大多数情况下不需要直接操作 DOM。

但有些事情必须拿到真实的 DOM 元素或子组件才能做：

- 页面打开后，让搜索框自动获得焦点。
- 读取元素的尺寸、滚动位置。
- 调用第三方库，而这个库要求传入一个 DOM 元素，比如图表库、富文本编辑器。
- 父组件需要调用子组件内部的方法，比如让子组件清空表单、重新加载列表。

模板引用就是 Vue 提供的、在声明式写法里获取这些对象的方式。

**简明回答**

- 在模板里给元素加 `ref="inputRef"`，在脚本里写 `const inputRef = ref(null)`。名字要一致。
- 组件挂载完成后，`inputRef.value` 就是这个 DOM 元素。在 `setup` 执行时，页面还没有渲染，所以 `inputRef.value` 是 `null`。
- 如果元素被 `v-if` 移除，对应的模板引用会变回 `null`。使用前要判断是否为空。
- 模板引用放在组件上时，拿到的是**子组件实例**，不是 DOM 元素。
- 使用 `<script setup>` 的子组件默认是**封闭**的：父组件通过模板引用拿不到子组件内部的变量和方法。子组件需要用 `defineExpose` 明确暴露允许父组件访问的内容。
- 在 `v-for` 里使用模板引用时，拿到的是一个元素数组，顺序不保证和数据源顺序一致。

**延伸：一段实际运行过的代码**

下面这段代码在测试环境用 Vue 3.5 和无界面浏览器实际运行过。

输入：页面上有一个搜索输入框和一个子组件。子组件内部有计数 `count` 和重置方法 `reset`，只通过 `expose` 暴露了 `reset`。页面挂载后打印模板引用的值，并让输入框获得焦点；之后点击「隐藏输入框」，再打印输入框的模板引用。

执行顺序：

1. `setup` 执行，此时模板还没有渲染，打印 `inputRef.value`。
2. Vue 渲染模板，把输入框放进 `inputRef.value`，把子组件实例放进 `childRef.value`。
3. `onMounted` 执行，打印输入框标签名，调用 `focus()`，再检查子组件实例上能看到哪些内容。
4. 点击按钮，`show` 变成 `false`，`v-if` 移除输入框。等待 DOM 更新后，打印 `inputRef.value`。

```html
<div id="app"></div>
<script src="./vue.global.js"></script>
<script>
const { createApp, ref, onMounted, nextTick } = Vue;

const Child = {
  setup(props, { expose }) {
    const count = ref(0);
    const reset = () => { count.value = 0; };
    expose({ reset });
    return { count };
  },
  template: `<button>子组件计数：{{ count }}</button>`
};

const App = {
  components: { Child },
  setup() {
    const inputRef = ref(null);
    const childRef = ref(null);
    const show = ref(true);
    console.log('setup 执行时，inputRef.value = ' + inputRef.value);
    onMounted(() => {
      console.log('onMounted 时，inputRef 拿到的是：<' + inputRef.value.tagName.toLowerCase() + '>');
      inputRef.value.focus();
      console.log('调用 focus() 后，当前获得焦点的元素是：' + document.activeElement.tagName.toLowerCase());
      console.log('childRef.value 上能看到的方法：' + Object.keys(childRef.value).join(', '));
      console.log('childRef.value.count = ' + childRef.value.count + '，childRef.value.reset 是否存在：' + (typeof childRef.value.reset));
    });
    const hide = async () => {
      show.value = false;
      await nextTick();
      console.log('输入框被 v-if 移除后，inputRef.value = ' + inputRef.value);
    };
    return { inputRef, childRef, show, hide };
  },
  template: `
    <input v-if="show" ref="inputRef" placeholder="搜索订单号" />
    <Child ref="childRef" />
    <button id="hideBtn" @click="hide">隐藏输入框</button>
  `
};

createApp(App).mount('#app');
setTimeout(() => document.getElementById('hideBtn').click(), 300);
</script>
```

关键行说明：

- `ref="inputRef"`：模板上的标记，名字和脚本里的 `inputRef` 对应。
- `expose({ reset })`：子组件只把 `reset` 暴露给父组件。在 `<script setup>` 里，对应的写法是 `defineExpose({ reset })`。
- `onMounted`：挂载完成后才能安全地使用 `inputRef.value`。
- `await nextTick()`：`nextTick` 会等到 Vue 把这一轮数据变化引起的 DOM 更新做完。第 1 周讲过它。

实际运行输出：

```
setup 执行时，inputRef.value = null
onMounted 时，inputRef 拿到的是：<input>
调用 focus() 后，当前获得焦点的元素是：input
childRef.value 上能看到的方法：reset
childRef.value.count = undefined，childRef.value.reset 是否存在：function
输入框被 v-if 移除后，inputRef.value = null
```

输出说明：

- `setup` 执行时还没有 DOM，所以是 `null`。
- 挂载后拿到的是 `<input>` 元素，`focus()` 生效。
- 子组件只暴露了 `reset`，所以父组件能调用 `reset`，但拿不到内部的 `count`。
- 输入框被 `v-if` 移除后，模板引用回到 `null`。

**延伸：`<script setup>` 里的写法**

在 `<script setup>` 中，写法更简单：

```vue
<template>
  <input ref="inputRef" placeholder="搜索订单号" />
  <OrderForm ref="formRef" />
</template>

<script setup>
import { ref, onMounted } from 'vue'
import OrderForm from './OrderForm.vue'

const inputRef = ref(null)
const formRef = ref(null)

onMounted(() => {
  inputRef.value?.focus()
})

function clearForm() {
  formRef.value?.reset()
}
</script>
```

- 变量名 `inputRef` 要和模板里的 `ref="inputRef"` 一致。
- `inputRef.value?.focus()` 里的 `?.` 是可选链：如果 `inputRef.value` 是 `null` 或 `undefined`，就不继续调用，也不会报错。
- Vue 3.5 还提供了 `useTemplateRef('inputRef')`，用字符串指定模板引用的名字，适合变量名和模板名字需要分开，或者名字是动态的情况。普通场景下，同名的 `ref(null)` 仍然是常见写法。

子组件 `OrderForm.vue` 如果使用 `<script setup>`：

```vue
<script setup>
import { ref } from 'vue'

const keyword = ref('')

function reset() {
  keyword.value = ''
}

defineExpose({ reset })
</script>
```

`defineExpose` 是编译器处理的宏，不需要手动导入。没有它时，父组件通过 `formRef.value.reset()` 调用会失败，因为 `reset` 没有暴露出来。

**延伸：为什么子组件默认不暴露内部内容**

组件的意义之一是**封装**：内部状态和方法由组件自己管理，外部通过 `props`（父传子的数据）和事件（子传父的通知）交流。

如果父组件可以随意读写子组件内部的所有状态，子组件的内部实现就被外部依赖了。以后子组件改了内部变量名，父组件也可能跟着出错。

所以 `<script setup>` 默认不把内部内容暴露给模板引用。确实需要父组件调用某个方法时，用 `defineExpose` 明确列出，相当于给父组件开一个很小的接口。

使用选项式 API 或者没有 `<script setup>` 的组件时，父组件通过模板引用可以访问组件实例上的公开属性和方法，行为和 `<script setup>` 不同。面试时可以说明：默认封闭这一点主要针对 `<script setup>`。

**对比**

| 写法 | 拿到什么 | 适合做什么 |
| --- | --- | --- |
| 元素上的模板引用 | DOM 元素 | 聚焦、测量尺寸、接入需要 DOM 的第三方库 |
| 组件上的模板引用 | 子组件实例（`<script setup>` 下只有暴露的内容） | 调用子组件明确暴露的方法 |
| `props` 和事件 | 数据向下、通知向上 | 父子组件之间常规的数据和操作传递 |
| `v-model` | 双向绑定的值 | 表单输入等需要同步一个值的场景 |

能用数据和事件表达的逻辑，优先用数据和事件。模板引用适合那些必须接触真实元素或必须调用子组件内部动作的情况。

**边界**

- **不要在渲染期间依赖模板引用**：模板引用是在渲染之后才填上的。在 `setup` 同步代码里直接使用，通常是 `null`。
- **`v-if` 会让引用消失**：条件为假时元素不存在，引用是 `null`。从隐藏切换到显示后，要等 DOM 更新完成，才能拿到新元素。
- **响应式数据变化是异步更新 DOM 的**：修改数据后立刻读取模板引用，可能还是旧的 DOM。需要等更新完成时，使用 `nextTick`。
- **`v-for` 中的引用是数组**：不要假设数组下标和数据顺序永远一致，尤其在列表排序、过滤之后。
- **不要用模板引用代替状态**：比如直接改 `inputRef.value.value` 来设置输入框内容，会绕开 Vue 的数据驱动。输入框内容应该绑定到响应式数据上。
- **服务端渲染**：如果页面在服务器上先生成 HTML，服务器上没有浏览器 DOM，模板引用在服务器执行阶段不可用。相关操作应放在挂载之后的浏览器端逻辑里。

**教学示例：打开编辑弹窗后，输入框没有自动聚焦**

一个教学示例是：订单列表页面有一个「编辑」按钮。点击后弹出编辑窗口，窗口里有订单备注输入框。需求是：弹窗打开后，输入框自动获得焦点，方便直接输入。

发生过程：

1. 开发者在输入框上写了 `ref="remarkRef"`，并在脚本里声明 `const remarkRef = ref(null)`。
2. 点击「编辑」时，代码把 `dialogVisible` 设为 `true`，然后立刻调用 `remarkRef.value.focus()`。
3. 这时弹窗还没有渲染出来。Vue 会把这一轮的数据变化合并起来，稍后才更新 DOM。所以 `remarkRef.value` 仍然是 `null`，调用 `focus()` 报错，或者因为用了可选链而什么也没发生。
4. 另一种情况是：弹窗内容是一个子组件，开发者想在打开时调用子组件的 `reset()` 清空上次输入。父组件拿到了子组件的模板引用，但子组件使用 `<script setup>`，没有 `defineExpose({ reset })`，调用 `reset` 失败。
5. 用户看到的现象是：弹窗打开了，但光标不在输入框里；再次打开时，上次输入的内容还在。

处理思路：

1. 修改 `dialogVisible` 后，先 `await nextTick()`，等弹窗和输入框渲染完成，再调用 `remarkRef.value?.focus()`。也可以在弹窗组件自己的挂载完成时机里聚焦。
2. 调用前判断模板引用是否为空，避免元素因为 `v-if` 不存在时报错。
3. 如果要调用子组件方法，让子组件用 `defineExpose` 暴露 `reset`，父组件只调用暴露出来的方法。
4. 能用 `props` 表达的状态，比如「当前备注内容」，仍然通过数据和 `v-model` 传递，不通过模板引用直接改子组件内部变量。
5. 验证时分别检查：第一次打开、关闭后再打开、弹窗内容由 `v-if` 控制这几种情况。

这个示例说明：模板引用的值取决于 DOM 是否已经渲染。拿到 `null` 时，先检查使用时机，以及元素是否被条件渲染移除，而不是先怀疑 `ref` 声明写错。

**两年经验口径**

> 模板引用用来在 Vue 里拿到真实的 DOM 元素或子组件实例。模板上写 `ref="inputRef"`，脚本里声明同名的 `ref(null)`，挂载完成后 `inputRef.value` 才有值。`setup` 执行时页面还没渲染，所以是 `null`；元素被 `v-if` 移除后也会变回 `null`。数据变化后 DOM 是异步更新的，需要等渲染完成时用 `nextTick`。模板引用放在组件上时，如果子组件是 `<script setup>`，默认拿不到内部方法，子组件要用 `defineExpose` 明确暴露。父子通信优先用 `props` 和事件，模板引用用于聚焦、测量、接入第三方库，或者调用子组件明确暴露的方法。

### 4. Java / Spring：注解（Annotation）是什么？自定义注解怎么写？`@Retention` 的 `SOURCE`、`CLASS`、`RUNTIME` 有什么区别？为什么有的注解运行时读不到？Spring 是怎么根据自定义注解做操作日志这类功能的？

**这是什么**

先把几个词讲清楚：

- **注解**（Annotation）：写在类、方法、字段、参数等位置上的一种**标记**，以 `@` 开头。比如 `@Override`、`@Service`、`@Transactional`。
- **元数据**（metadata）：描述数据的数据。注解本身通常不直接执行业务逻辑，它只是告诉别人：「这里有这样一个标记，附带这些信息」。
- **反射**（Reflection）：程序在运行时查看类、方法、字段的信息，并读取它们身上注解的能力。比如运行时问：「`create` 这个方法上有没有 `@OpLog`？」
- **元注解**（meta-annotation）：用来标注「注解」的注解。自定义注解时，通常要写 `@Retention` 和 `@Target`。
- **`@Retention`**：规定注解保留到什么阶段。
- **`@Target`**：规定注解可以写在哪些位置，比如只能写在方法上，或者可以写在类上。
- **AOP**（Aspect Oriented Programming，面向切面编程）：把日志、事务、权限这类多个业务方法都要做的事情抽出来，在方法调用前后统一执行。第 2 周讲过它通常通过代理实现。
- **代理对象**：Spring 为 Bean 生成的一个包装对象。外部调用先经过代理，代理可以在真正的方法执行前后加入额外逻辑。

**为什么需要它**

在注解出现之前，很多配置写在 XML 文件里，代码和配置分开，修改时要两边对照。注解可以把说明直接写在对应的代码旁边。

更重要的是，注解提供了一种统一的「声明」方式：

- 告诉编译器：`@Override` 表示这个方法应该重写父类方法，写错了编译器会报错。
- 告诉框架：`@Service` 表示这个类交给 Spring 管理；`@Transactional` 表示这个方法需要事务。
- 告诉自己写的处理逻辑：比如自定义 `@OpLog("删除订单")`，表示这个方法执行时要记录一条操作日志。

业务方法本身只关心业务。记录日志、校验权限这些附加动作，可以通过注解标记，再由统一的处理逻辑完成。

**简明回答**

- 注解是一种标记，本身不执行逻辑。真正起作用的是读取注解的编译器、框架或自己写的代码。
- 自定义注解用 `@interface` 声明，里面可以定义属性，属性可以有默认值。
- `@Retention` 有三种取值：
  - `SOURCE`：只保留在源代码里，编译后丢弃。`@Override` 就是这种。
  - `CLASS`：保留到 class 文件中，但运行时不能通过反射读取。如果 `@Retention` 不写，默认是 `CLASS`。
  - `RUNTIME`：保留到运行时，可以通过反射读取。Spring 在运行时处理的注解需要这种保留策略。
- `@Target` 限制注解能写的位置，比如 `ElementType.METHOD` 表示只能写在方法上。
- Spring 中常见做法是：自定义一个运行时注解，再用 AOP 拦截带有这个注解的方法，在方法前后读取注解属性并执行附加逻辑。

**延伸：自定义注解怎么写**

```java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface OpLog {
  String value();
  boolean saveParams() default true;
}
```

逐行说明：

- `@interface OpLog`：声明一个名叫 `OpLog` 的注解。注意是 `@interface`，不是 `interface`。
- `@Retention(RetentionPolicy.RUNTIME)`：运行时可以通过反射读取。
- `@Target(ElementType.METHOD)`：只能写在方法上。
- `String value();`：注解属性。使用时可以写 `@OpLog("创建订单")`。如果属性名叫 `value`，并且只写这一个属性，名字可以省略。
- `boolean saveParams() default true;`：带默认值的属性。不写时默认为 `true`。

使用：

```java
public class OrderService {
  @OpLog("创建订单")
  public void create() { }

  @OpLog(value = "删除订单", saveParams = false)
  public void delete() { }

  public void plain() { }
}
```

**延伸：一段实际运行过的代码**

下面这段代码在测试环境用 JDK 21 实际运行过。它用反射遍历 `OrderService` 的方法，读取 `@OpLog`。另外定义了两个注解 `SourceOnly` 和 `ClassOnly`，分别保留在源代码阶段和 class 文件阶段，用来观察运行时能不能读到。

```java
import java.lang.annotation.*;
import java.lang.reflect.*;

public class Anno {
  @Retention(RetentionPolicy.SOURCE)
  @interface SourceOnly { }

  @Retention(RetentionPolicy.CLASS)
  @interface ClassOnly { }

  @Retention(RetentionPolicy.RUNTIME)
  @Target(ElementType.METHOD)
  @interface OpLog {
    String value();
    boolean saveParams() default true;
  }

  static class OrderService {
    @OpLog("创建订单")
    public void create() { }

    @OpLog(value = "删除订单", saveParams = false)
    public void delete() { }

    @SourceOnly @ClassOnly
    public void plain() { }
  }

  public static void main(String[] args) {
    for (Method m : OrderService.class.getDeclaredMethods()) {
      OpLog op = m.getAnnotation(OpLog.class);
      if (op != null) {
        System.out.println(m.getName() + " -> 操作=" + op.value()
            + "，saveParams=" + op.saveParams());
      } else {
        System.out.println(m.getName() + " -> 没有 OpLog");
      }
      if (m.getName().equals("plain")) {
        System.out.println("   plain 上运行时可见的注解个数: " + m.getAnnotations().length);
      }
    }
    System.out.println("OpLog 自己身上的注解:");
    for (Annotation a : OpLog.class.getAnnotations()) {
      System.out.println("   " + a);
    }
  }
}
```

关键行说明：

- `OrderService.class.getDeclaredMethods()`：拿到这个类自己声明的方法。返回顺序不保证和源码中的书写顺序一致。
- `m.getAnnotation(OpLog.class)`：读取方法上的 `@OpLog`。如果没有，或者注解不是运行时保留，返回 `null`。
- `m.getAnnotations()`：返回这个方法上所有运行时可见的注解。
- `OpLog.class.getAnnotations()`：查看注解类型 `OpLog` 自己身上的元注解。

实际运行输出：

```
delete -> 操作=删除订单，saveParams=false
create -> 操作=创建订单，saveParams=true
plain -> 没有 OpLog
   plain 上运行时可见的注解个数: 0
OpLog 自己身上的注解:
   @Retention(RUNTIME)
   @Target({METHOD})
```

输出说明：

- `create` 和 `delete` 上的 `@OpLog` 能在运行时读到，属性值也和声明一致。`delete` 显式把 `saveParams` 设成了 `false`。
- `plain` 上虽然写了 `@SourceOnly` 和 `@ClassOnly`，但运行时可见的注解个数是 0。`SOURCE` 在编译后已经丢弃；`CLASS` 虽然在 class 文件里，但反射读不到。
- `OpLog` 自己身上能看到 `@Retention(RUNTIME)` 和 `@Target({METHOD})`。

**延伸：三种保留策略分别给谁用**

- **`SOURCE`**：给编译器或源代码检查工具看。编译生成 class 文件时就丢掉，所以不会进入运行时。适合只需要在编译阶段检查的标记。
- **`CLASS`**：写进 class 文件，但 JVM 加载类后，反射 API 不会把它当作可读取的运行时注解。默认保留策略就是它。有些工具会直接分析 class 文件，这时 `CLASS` 级别的注解仍然有用。
- **`RUNTIME`**：运行时可以通过反射读取。Spring 启动后扫描注解、AOP 在调用时判断方法上有没有某个注解，都依赖运行时能读到注解。

所以，自定义一个要给 Spring 或自己的反射代码使用的注解时，如果忘了写 `@Retention(RetentionPolicy.RUNTIME)`，注解虽然写在代码上，运行时却读不到，相关功能就像没生效一样。

**延伸：Spring 怎样配合自定义注解**

以操作日志为例，整体过程可以分成四步：

1. 定义运行时注解 `@OpLog`，写在需要记录日志的业务方法上。
2. 写一个切面类，用 `@Aspect` 标记，并交给 Spring 管理。
3. 在切面里定义通知，比如 `@Around("@annotation(opLog)")`。意思是：拦截带有 `@OpLog` 注解的方法，并把这个注解对象传给通知方法。
4. 通知里先执行原方法，再根据 `opLog.value()` 和执行结果记录日志；如果原方法抛出异常，按需要记录失败日志，然后继续把异常抛出去。

示意代码：

```java
@Aspect
@Component
public class OpLogAspect {
  @Around("@annotation(opLog)")
  public Object around(ProceedingJoinPoint pjp, OpLog opLog) throws Throwable {
    Object result = pjp.proceed();
    // 记录操作名称 opLog.value()、当前用户、是否保存参数等
    return result;
  }
}
```

- `pjp.proceed()`：调用原来的业务方法。
- `@annotation(opLog)`：按方法上的注解匹配，并把注解绑定到参数 `opLog`。
- 这段是结构示意，用来说明注解和切面如何配合，不是完整的日志组件实现。

因为 Spring AOP 默认通过代理调用，真正执行附加逻辑的是代理对象。第 2 周讲过：同一个类内部直接调用自己的方法，不会经过代理，切面也就不会执行。自定义注解切面同样受这个限制。

**对比**

| 对比点 | 注解 | 普通接口 | 配置文件 |
| --- | --- | --- | --- |
| 作用 | 给代码加标记和附加信息 | 定义方法约定，由实现类完成 | 在代码外提供配置 |
| 本身是否执行逻辑 | 否 | 接口方法由实现类执行 | 否 |
| 谁来读取 | 编译器、框架、反射代码 | 编译器和调用方 | 框架或程序读取 |
| 典型用途 | `@Override`、`@Transactional`、自定义 `@OpLog` | `List`、业务接口 | 数据源地址、端口 |

注解和接口都可以表达「这是什么」，但注解是附加在代码上的说明，不会因为实现了某个注解就自动拥有行为。

**边界**

- **注解属性类型有限制**：只能是基本类型、`String`、`Class`、枚举、其他注解，以及这些类型的数组。不能用普通对象作为注解属性。
- **方法注解不会自动被子类继承**：`@Inherited` 只对类上的注解有效，而且只表示子类可以继承父类**类上**的注解。方法上的注解不会因为重写就自动带到子类方法上。Spring 提供了 `AnnotatedElementUtils` 这类工具，用来查找方法及其接口、父类上的注解，具体行为要按使用的工具确认。
- **注解可以重复吗**：默认同一个位置不能重复写同一个注解。要重复使用，需要配合 `@Repeatable`。
- **读取注解有成本**：反射读取注解比直接调用方法慢。框架通常会缓存解析结果，业务代码里不要在高频循环中反复反射解析。
- **代理方式会影响能看到哪个注解**：注解写在接口方法上还是实现类方法上，以及使用 JDK 动态代理还是 CGLIB 代理，可能影响切面能否匹配到注解。排查「注解不生效」时，要确认注解写在实际被代理调用的方法上。

**教学示例：加了操作日志注解，数据库里却没有日志**

一个教学示例是：后台管理系统要求记录「谁在什么时候删除了订单」。开发者自定义了 `@OpLog`，并写了切面，希望在删除订单的方法执行后保存一条操作日志。

发生过程：

1. 开发者写了 `@interface OpLog`，加上了 `@Target(ElementType.METHOD)`，但没有写 `@Retention(RetentionPolicy.RUNTIME)`。
2. 删除订单的方法上写了 `@OpLog("删除订单")`，代码能编译通过，看起来没有问题。
3. 应用启动后，切面按注解匹配方法。因为默认保留策略是 `CLASS`，运行时反射读不到 `@OpLog`，切面匹配不到这个方法。
4. 用户删除订单后，订单确实删除了，但操作日志表里没有记录。日志里也没有明显异常，因为方法本身正常执行，只是附加逻辑没有被触发。
5. 补上 `RUNTIME` 之后，通过接口调用删除方法时可以记录日志。后来又发现：同一个类里的另一个方法直接调用 `this.delete()`，这次删除仍然没有日志。原因是内部调用没有经过 Spring 代理。

处理思路：

1. 检查自定义注解是否声明了 `@Retention(RetentionPolicy.RUNTIME)`，以及 `@Target` 是否允许写在方法上。
2. 检查切面类是否被 Spring 管理，是否开启了对应的 AOP 支持，切点表达式是否写对。
3. 检查调用是否经过代理。避免在同一个类内部直接调用需要被切面处理的方法；可以从外部通过注入的 Bean 调用，或者把需要记录日志的逻辑放到会被外部调用的方法上。
4. 检查注解写的位置是否是代理实际拦截的方法，避免只写在接口上、而匹配逻辑查找的是实现类方法，或者反过来。
5. 用一次真实调用验证日志表是否新增记录，同时验证异常情况下是否按设计记录失败日志。

这个示例说明：注解只是标记。它能不能起作用，取决于保留策略、读取它的代码，以及调用是否经过会读取它的代理。

**两年经验口径**

> 注解是写在类、方法等位置上的标记，本身不执行逻辑，要由编译器、框架或反射代码读取后才起作用。自定义注解用 `@interface` 声明，通常配合 `@Retention` 和 `@Target`。`SOURCE` 只在源代码里，`CLASS` 保留到 class 文件但运行时反射读不到，而且是默认值；`RUNTIME` 才能在运行时读取。Spring 里做操作日志时，我会定义运行时注解，再用 AOP 拦截带这个注解的方法，读取注解属性后记录日志。排查注解不生效时，会检查保留策略、切面是否生效、注解位置，以及是否发生了同类内部调用导致没有经过代理。

## 今天动手

今天是第 7 周第 1 天，继续做综合错题与高频题轮换。动手练习放在本机或一次性的测试环境里做，不要在生产库上改数据，也不要改动生产服务的线程池配置。

如果本机能运行 Java，可以照着第 1 题写一个容量为 2 的 `ArrayBlockingQueue`，分别调用 `add`、`offer`、带超时的 `offer`，观察队列满时的不同结果；再对空队列调用 `poll` 和 `take`，用另一个线程延迟放入元素，观察 `take` 会等待。口头说明这三组方法的区别，以及线程池为什么使用有界队列更可控。

如果本地有 MySQL 或 MariaDB 测试库，可以建第 2 题里的 `orders` 表，分别执行 `WHERE` 过滤后再分组、加上 `HAVING count(*) >= 2`、把 `count(*)` 写进 `WHERE` 三种 SQL，对比结果和报错。再分别把别名写在 `WHERE` 和 `HAVING` 里，观察哪个会报错。口头说明逻辑执行顺序里 `WHERE`、`GROUP BY`、`HAVING`、`SELECT` 的先后。

如果本地有 Vue3 项目，可以写一个输入框模板引用，分别在 `setup` 和 `onMounted` 里打印它的值，再在挂载后调用 `focus()`。然后用 `v-if` 隐藏输入框，观察引用是否变回 `null`。再写一个 `<script setup>` 子组件，父组件通过模板引用调用子组件方法，分别在有和没有 `defineExpose` 时试一次。

最后写一个自定义注解 `@OpLog`，先不写 `@Retention(RetentionPolicy.RUNTIME)`，用反射读取方法上的注解，确认读不到；再加上 `RUNTIME` 后重新读取。口头说明 `SOURCE`、`CLASS`、`RUNTIME` 的区别，以及 Spring 切面为什么依赖运行时可见的注解。

