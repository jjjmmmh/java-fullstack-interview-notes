# 2026-12-17 第 7 周第 2 天：线程状态与 wait/sleep、DELETE 与 TRUNCATE 与 DROP、动态组件、序列化

今天是 **12 月 17 日，第 7 周第 2 天**。从 11 月 4 日开始的四周冲刺已经在 12 月 1 日收束，之后改为综合错题与高频题轮换：从 Java、JVM、MySQL、Redis、Spring、Vue、Linux、Docker 这些已经铺过的方向里，抽出还没有单独讲透、但面试里很常见的题，并避开最近两天刚讲过的原题。前两天的题目是：12 月 15 日的 `LinkedHashMap` 与 LRU、`ReentrantReadWriteLock` 读写锁、`LEFT JOIN` 的 `ON` 与 `WHERE`、Linux 日志排查；12 月 16 日的阻塞队列 `BlockingQueue`、`WHERE` 与 `HAVING`、Vue3 模板引用与 `defineExpose`、自定义注解与 `Retention`。今天四道题换成：

1. **Java 并发：Java 线程有哪几种状态？`sleep()` 和 `wait()` 有什么区别？为什么 `wait()`、`notify()` 必须在 `synchronized` 里调用？为什么 `wait()` 要放在 `while` 循环里，而不是 `if` 里？** 之前讲过锁、死锁和阻塞队列，它们背后都离不开线程状态的变化，今天把这条线单独讲清楚。
2. **MySQL：`DELETE`、`TRUNCATE` 和 `DROP` 有什么区别？为什么 `TRUNCATE` 之后用 `ROLLBACK` 找不回数据？它们对自增主键、触发器、事务分别有什么影响？** 第 6 周讲自增主键跳号时提到过 `TRUNCATE` 会重置自增值，今天把三条“删除”语句完整对比。
3. **Vue3：动态组件 `<component :is="...">` 是什么？切换标签页时，为什么组件里填的内容会丢？`<keep-alive>` 包住动态组件后发生了什么变化？** 第 3 周讲过 `keep-alive`，今天从“同一个位置换着显示不同组件”这个角度再看一次。
4. **Java 基础：Java 序列化是什么？为什么需要它？`serialVersionUID` 是干什么的？`transient` 和 `static` 字段会被序列化吗？序列化有哪些安全风险？** 之前的笔记里零散提到过序列化，今天作为一道基础题完整讲。

以下案例都是**教学示例**，用来理解问题，不是核实过的事故，也不要直接当作自己的项目经历。文中标出“实际运行输出”的结果，来自在测试环境（JDK 21、MariaDB 11.8、Vue 3.5、无头 Chrome）里真实执行的代码和 SQL；其余过程描述是为了讲清原理。

### 1. Java 并发：Java 线程有哪几种状态？`sleep()` 和 `wait()` 有什么区别？为什么 `wait()`、`notify()` 必须在 `synchronized` 里调用？为什么 `wait()` 要放在 `while` 循环里，而不是 `if` 里？

**这是什么**

先把几个词讲清楚：

- **线程**（Thread）：程序里一条独立的执行路线。一个 Java 程序启动后至少有一条线程（主线程），也可以再开多条线程同时做事，比如一条线程处理用户请求，另一条线程在后台发短信。
- **线程状态**（thread state）：一条线程在某一时刻“处在哪一步”。它可能还没启动，可能正在运行，可能在等一把锁，可能在等别人通知，也可能已经结束。Java 用一个枚举 `Thread.State` 来表示这些状态。
- **锁**（lock）：多个线程要修改同一份数据时，用来保证“同一时刻只有一个线程能进入某段代码”的机制。`synchronized` 就是 Java 最常见的加锁写法。拿到锁的线程才能执行被保护的代码，其他线程要在外面等。
- **监视器**（monitor）：每个 Java 对象内部都关联着一个用于同步的结构，可以理解成这个对象自带的“门锁 + 等候区”。`synchronized (obj)` 就是去拿 `obj` 这把门锁。
- **等待**与**唤醒**：线程可以主动说“我先停下，等别人通知我”，这叫等待；另一个线程说“条件好了，你可以继续了”，这叫唤醒。`wait()` 和 `notify()` 就是做这两件事的方法。

**为什么需要了解线程状态**

线上排查问题时，经常要看线程此刻在干什么。比如接口卡住了，用 `jstack`（JDK 自带的、打印所有线程当前执行位置和状态的工具）导出线程信息，就能看到哪些线程在等锁、哪些线程在等通知、哪些线程在睡眠。看不懂状态名，就很难判断“是程序在正常等待，还是已经卡住了”。

另外，`sleep()` 和 `wait()` 都会让线程暂停，但暂停的原因、会不会放开锁、怎么继续，都不一样。这是面试里非常常见的对比题。

**简明回答**

Java 线程有 **6 种状态**：

| 状态 | 通俗含义 | 常见进入方式 |
| --- | --- | --- |
| `NEW` | 线程对象已经创建，但还没有调用 `start()` | `new Thread(...)` |
| `RUNNABLE` | 正在运行，或者已经准备好、在等 CPU 分配时间 | 调用 `start()` 之后 |
| `BLOCKED` | 想进入 `synchronized`，但这把锁正被别的线程拿着，只能在门外等 | 竞争 `synchronized` 锁失败 |
| `WAITING` | 无限期等待，直到别的线程明确通知或中断 | `wait()`（不带时间）、`join()`（不带时间）、`LockSupport.park()` |
| `TIMED_WAITING` | 带时间上限的等待，时间到了会自己继续 | `sleep(时间)`、带时间的 `wait(时间)`、带时间的 `join(时间)` |
| `TERMINATED` | 线程的 `run()` 执行完了，或者因为异常结束了 | 执行结束 |

几点说明：

- Java 把“正在 CPU 上跑”和“准备好了但还没轮到”都归到 `RUNNABLE`。所以看到 `RUNNABLE`，不一定说明它此刻正在消耗 CPU。
- 等待 `ReentrantLock` 这类锁时，线程通常显示为 `WAITING` 或 `TIMED_WAITING`，而不是 `BLOCKED`。`BLOCKED` 专门指等 `synchronized` 的监视器锁。
- 线程结束后是 `TERMINATED`，不能再次调用 `start()`，否则会抛 `IllegalThreadStateException`。

`sleep()` 和 `wait()` 的区别：

| 对比项 | `Thread.sleep(时间)` | `obj.wait()` |
| --- | --- | --- |
| 属于谁 | `Thread` 类的静态方法 | `Object` 类的方法，所有对象都有 |
| 目的 | 让当前线程暂停一段时间 | 让当前线程等待某个条件，由别的线程通知 |
| 是否需要持有锁 | 不需要 | 必须持有 `obj` 的锁，否则抛 `IllegalMonitorStateException` |
| 会不会释放锁 | **不会**释放已经持有的锁 | **会**释放 `obj` 的锁，醒来后要重新抢到锁才能继续 |
| 怎么继续 | 时间到了自己继续，或者被中断 | 被 `notify()` / `notifyAll()` 唤醒、被中断，或者带时间的等待超时 |
| 暂停后的状态 | `TIMED_WAITING` | 不带时间是 `WAITING`，带时间是 `TIMED_WAITING` |

**延伸：一段实际运行过的代码**

下面的代码在测试环境用 JDK 21 实际运行过。

第一段观察几种状态之间的变化：

```java
static final Object lock = new Object();

Thread t = new Thread(() -> {
    synchronized (lock) {
        try { lock.wait(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }
    try { Thread.sleep(400); } catch (InterruptedException ignored) {}
}, "worker");
t.start();
Thread.sleep(100);
System.out.println("A1 worker 调用 wait() 后: " + t.getState());

Thread rival = new Thread(() -> {
    synchronized (lock) {
        lock.notify();   // 唤醒 worker，但 rival 还没退出 synchronized，锁仍在 rival 手里
        try { Thread.sleep(500); } catch (InterruptedException ignored) {}
    }
}, "rival");
rival.start();
Thread.sleep(150);
System.out.println("A2 被 notify 后、rival 仍持有 lock 时: " + t.getState());
rival.join();
t.join();
System.out.println("A3 rival 释放锁、worker 执行结束后: " + t.getState());
```

输入：一个线程 `worker` 和一个线程 `rival`，它们共用同一个对象 `lock`。

执行顺序：

1. 创建 `worker` 时还没有调用 `start()`，此时状态是 `NEW`。
2. `worker` 启动后进入 `synchronized (lock)`，然后调用 `lock.wait()`。`wait()` 会让它放开 `lock` 并进入等待，所以是 `WAITING`。
3. `rival` 启动，拿到 `lock`，调用 `lock.notify()` 通知 `worker`。但 `rival` 通知完之后还要在锁里睡 500 毫秒，锁没有马上放开。
4. `worker` 被通知后并不能立刻继续，它必须重新拿到 `lock`。此时锁在 `rival` 手里，所以 `worker` 在门外等，状态是 `BLOCKED`。
5. `rival` 睡完退出 `synchronized`，放开锁。`worker` 拿到锁，`wait()` 返回，方法执行结束，状态变成 `TERMINATED`。

实际运行输出（连续运行 3 次，结果一致）：

```text
A1 worker 调用 wait() 后: WAITING
A2 被 notify 后、rival 仍持有 lock 时: BLOCKED
A3 rival 释放锁、worker 执行结束后: TERMINATED
```

在另一段测试代码里还观察到：线程创建后、启动前是 `NEW`；`worker` 被唤醒、重新拿到锁并进入 `sleep(400)` 时，状态是 `TIMED_WAITING`；另一个线程调用 `t.join()` 等 `worker` 结束时，这个等待线程的状态是 `WAITING`。

**延伸：`sleep()` 不释放锁**

第二段代码让一个线程拿到对象 `m` 的锁后睡 600 毫秒，主线程同时尝试进入 `synchronized (m)`：

```java
Thread sleeper = new Thread(() -> {
    synchronized (m) {
        System.out.println("   sleeper 拿到 m，开始 sleep(600)");
        try { Thread.sleep(600); } catch (InterruptedException ignored) {}
        System.out.println("   sleeper 醒来并释放 m");
    }
});
sleeper.start();
Thread.sleep(100);
long s = System.currentTimeMillis();
synchronized (m) {
    System.out.println("   主线程等到 m，等待了约 " + (System.currentTimeMillis() - s) + " ms");
}
```

实际运行输出：

```text
   sleeper 拿到 m，开始 sleep(600)
   sleeper 醒来并释放 m
   主线程等到 m，等待了约 500 ms（sleep 期间锁没有放开）
```

主线程在 `sleeper` 已经睡了约 100 毫秒后才开始抢锁，结果又等了约 500 毫秒，直到 `sleeper` 睡完、退出 `synchronized` 才拿到 `m`。这说明：**线程在 `synchronized` 里调用 `sleep()`，手里的锁不会交给别人。** 如果换成 `wait()`，调用时就会把锁放开，别的线程可以进来。

**延伸：为什么 `wait()` 要写在 `while` 里**

第三段代码准备一个队列，里面只放 1 个订单，却有 2 个消费者线程在等。分别用 `if` 和 `while` 判断“队列是否为空”：

```java
synchronized (q) {
    try {
        if (useWhile) { while (q.isEmpty()) q.wait(); }
        else          { if (q.isEmpty()) q.wait(); }
    } catch (InterruptedException e) { return; }
    String got = q.poll();
    System.out.println("   " + Thread.currentThread().getName() + " 取到: " + got);
}
```

生产者放入一个订单后调用 `notifyAll()`，把两个等待的消费者都唤醒。

实际运行输出（连续运行 3 次，结果一致）：

```text
   [if]    消费者1 取到: 订单A
   [if]    消费者2 取到: null
   [while] 消费者1 取到: 订单A
```

按发生顺序解释：

1. 两个消费者启动时队列都是空的，于是都调用 `q.wait()` 等待。
2. 生产者放入“订单A”，调用 `notifyAll()`。两个消费者都被唤醒，但它们要一个一个重新拿到锁。
3. 消费者1 先拿到锁，取出“订单A”，队列又变空了。
4. 用 `if` 时，消费者2 醒来后**不会再检查**队列是否为空，直接往下执行 `q.poll()`。队列已经空了，`poll()` 返回 `null`。如果后面的代码以为拿到的一定是订单，就可能出现空指针异常。
5. 用 `while` 时，消费者2 醒来后会**重新检查**条件，发现队列又空了，于是再次 `wait()`。输出里只有消费者1 打印，消费者2 继续等待下一个订单，这才是正确行为。

所以结论是：**被唤醒，只代表“有人通知过”，不代表“条件一定成立”。** 醒来后必须重新检查条件，因此 `wait()` 要放在 `while` 循环里。

还有一个原因叫**虚假唤醒**（spurious wakeup）：在没有任何人调用 `notify()`、也没有中断、也没有超时的情况下，等待的线程也可能自己醒来。这种情况很少见，但规范允许它发生。用 `while` 重新检查条件，也能防住这种情况。

**延伸：为什么 `wait()`、`notify()` 必须在 `synchronized` 里**

在测试环境里，不持有 `lock` 就直接调用 `lock.wait()`，实际输出是：

```text
   锁外调用 wait(): java.lang.IllegalMonitorStateException
```

原因要从“检查条件”和“进入等待”这两步之间的空隙说起：

1. 消费者检查“队列是空的”。
2. 如果这时还没进入等待，生产者刚好放入订单并调用 `notify()`。
3. 消费者随后才进入等待。这个通知已经发出去了，但消费者当时还没在等，于是通知丢失。
4. 如果之后没有新的通知，消费者就可能一直等下去。这叫**丢失唤醒**（lost wakeup）。

把“检查条件 + 调用 `wait()`”放在同一个 `synchronized` 里，生产者“放入订单 + 调用 `notify()`”也必须拿到同一把锁，两边就不会交错。消费者要么在生产者通知之前已经进入等待，要么在拿到锁后发现队列已经有数据、根本不用等。

另外，`wait()` 的语义本身就是“放开这把锁并等待”，如果调用者根本没拿到锁，就没有锁可以放开，所以直接报错。

**对比：`wait()` / `notify()` 和 `Lock` 的 `Condition`**

- `wait()` / `notify()` 配合 `synchronized` 使用，一个锁对象只有一个等待集合。
- `ReentrantLock` 可以通过 `newCondition()` 创建**条件队列**（`Condition`），一个锁可以有多个条件队列。比如阻塞队列里，“队列不满”和“队列不空”就是两个条件，生产者等“不满”，消费者等“不空”，可以分别唤醒，避免 `notifyAll()` 把不相关的线程也叫醒。
- `Condition` 的 `await()` 对应 `wait()`，`signal()` 对应 `notify()`，`signalAll()` 对应 `notifyAll()`，同样要在持有锁时调用，也同样要在循环里检查条件。昨天讲的阻塞队列，内部就是用这种方式实现“满了等、空了等”的。

**`notify()` 和 `notifyAll()` 怎么选**

- `notify()` 只唤醒一个正在等待的线程，具体是哪一个不由程序指定。
- `notifyAll()` 唤醒所有正在等待的线程，它们再去竞争锁。
- 如果等待的线程在等不同的条件，用 `notify()` 可能刚好唤醒了一个条件并不满足的线程，而真正能继续的线程没被唤醒。拿不准时用 `notifyAll()` 更安全，代价是被唤醒的线程更多、竞争更多。

**边界**

- `sleep()` 不会释放锁。它会响应中断：睡眠中被中断会抛 `InterruptedException`，并清除中断标记。
- `wait()` 也必须处理 `InterruptedException`。捕获后常见做法是恢复中断标记：`Thread.currentThread().interrupt()`，让上层知道发生过中断。
- 带时间的 `wait(时间)` 超时后也会返回，同样要重新抢锁、重新检查条件。
- `Thread.yield()` 只是提示“可以让出 CPU”，不保证真的让出，也不改变锁的持有情况，不能当作可靠的同步手段。
- 调用 `run()` 不会启动新线程，只是在当前线程里执行这个方法；只有 `start()` 才会启动新线程。

**教学示例：后台任务线程偶尔“永远不干活”**

以下是教学示例。

背景：一个后台线程负责处理“待发送通知”队列。没有通知时，它调用 `queue.wait()` 等待；有新通知写入时，写入方调用 `queue.notify()`。

按发生顺序：

1. 后台线程检查队列为空，准备等待。
2. 写入通知的代码最初没有和后台线程使用同一把锁，或者检查条件用的是 `if`。
3. 某次写入刚好发生在“检查为空”和“进入等待”之间，通知发出时后台线程还没开始等，这次通知就丢了。
4. 之后如果一直没有新的通知，后台线程会一直停在等待状态。表现是：通知表里有待发送记录，但一直没有发出去；重启服务后又恢复正常，因为重启时会重新检查队列。
5. 用 `jstack` 查看时，这个后台线程长期处于 `WAITING`，栈里能看到 `Object.wait()`。

处理思路：

1. 检查等待方和通知方是否使用同一把锁，并且 `wait()`、`notify()` 都在 `synchronized` 内。
2. 把 `if` 改成 `while`，醒来后重新检查条件。
3. 对这类后台任务，可以考虑使用带超时的 `wait(时间)`，或者直接使用 `BlockingQueue.take()`，减少自己手写等待逻辑的出错机会。
4. 即使修好了通知逻辑，也可以保留一个定时扫描作为兜底：每隔一段时间检查一次待发送记录，避免极端情况下漏处理。

**两年经验口径**

> 线程有 6 种状态：NEW、RUNNABLE、BLOCKED、WAITING、TIMED_WAITING、TERMINATED。BLOCKED 是在等进入 synchronized，WAITING 是无限期等别人通知，sleep 和带超时的等待是 TIMED_WAITING。sleep 是 Thread 的方法，到时间自己醒，而且不会释放已经拿到的锁；wait 是 Object 的方法，必须在 synchronized 里调用，调用后会释放锁，要等 notify、notifyAll 或中断才能继续，醒来后还要重新抢锁。wait 要写在 while 里，因为被唤醒不代表条件成立，还可能出现虚假唤醒。我排查线程卡住时，会先用 jstack 看线程状态，区分是在等锁、在等通知，还是正常休眠。

### 2. MySQL：`DELETE`、`TRUNCATE` 和 `DROP` 有什么区别？为什么 `TRUNCATE` 之后用 `ROLLBACK` 找不回数据？它们对自增主键、触发器、事务分别有什么影响？

**这是什么**

先分清三个动作：

- **行**（row）：表里的一条记录，比如一个用户、一个订单。
- **表结构**（table structure）：表的定义，包括表名、有哪些列、每列是什么类型、有哪些索引。
- **`DELETE`**：删除表里的**行**。可以加 `WHERE` 只删一部分，也可以不加 `WHERE` 删掉全部行。表本身还在。
- **`TRUNCATE TABLE`**：清空一张表的**全部行**，表本身还在。它不能加 `WHERE`，不能只删一部分。
- **`DROP TABLE`**：把**整张表**删掉，包括表里的数据和表结构。之后这张表就不存在了。

再说两个相关概念：

- **事务**（transaction）：把多条 SQL 当成一个整体，要么全部生效（提交，`COMMIT`），要么全部撤销（回滚，`ROLLBACK`）。
- **DDL** 和 **DML**：DML（数据操作语言）是对表里数据的增删改，比如 `INSERT`、`UPDATE`、`DELETE`。DDL（数据定义语言）是对表结构的操作，比如 `CREATE TABLE`、`ALTER TABLE`、`DROP TABLE`。在 MySQL 里，`TRUNCATE TABLE` 也被归为 DDL。
- **隐式提交**（implicit commit）：有些语句执行时，会把当前事务里之前还没提交的修改自动提交掉，即使你没有写 `COMMIT`。DDL 语句通常会这样。

**为什么需要区分**

三条语句看起来都能“让数据不见”，但后果差别很大：

- 能不能按条件只删一部分；
- 删错了能不能回滚；
- 会不会影响自增主键接下来从几开始；
- 会不会触发为删除操作准备的触发器；
- 执行速度和锁的范围。

如果把它们当成一回事，最常见的后果就是：本来只想清空测试数据，结果用了不能回滚的语句，或者误删了表结构。

**简明回答**

| 对比项 | `DELETE` | `TRUNCATE TABLE` | `DROP TABLE` |
| --- | --- | --- | --- |
| 类型 | DML | DDL | DDL |
| 删除范围 | 可以加 `WHERE` 删部分行；不加则删全部行 | 只能清空全部行 | 删除整张表，包括结构 |
| 表结构 | 保留 | 保留 | 不保留 |
| 事务回滚（InnoDB） | 在事务中可以回滚 | 不能靠回滚恢复 | 不能靠回滚恢复 |
| 是否隐式提交 | 不会 | 会 | 会 |
| 自增主键 | 删除全部行后，自增值通常继续往后 | 自增值重置为初始值 | 表都没了 |
| 触发器 | 会触发行级 `DELETE` 触发器 | 不会触发行级 `DELETE` 触发器 | 表和触发器一起消失 |
| 返回的影响行数 | 返回实际删除的行数 | 不按实际行数返回（常见显示 0） | 不涉及 |
| 速度（大表清空） | 逐行删除，要记录撤销信息，通常较慢 | 通常更快，相当于重建一张空表 | 直接删除 |

一句话：**`DELETE` 删行，可以挑着删、可以回滚；`TRUNCATE` 清空整张表的数据，不能按条件、不能回滚；`DROP` 连表一起删掉。**

**延伸：用实际数据看差别**

下面的 SQL 在测试环境的 MariaDB 11.8 上实际执行过。准备两张结构相同的表，各插入 3 行：

```sql
CREATE TABLE t_del   (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(20)) ENGINE=InnoDB;
CREATE TABLE t_trunc (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(20)) ENGINE=InnoDB;
INSERT INTO t_del(name)   VALUES ('a'),('b'),('c');
INSERT INTO t_trunc(name) VALUES ('a'),('b'),('c');
```

**第一步：`DELETE` 在事务里回滚**

```sql
START TRANSACTION;
DELETE FROM t_del;
SELECT COUNT(*) AS del_in_tx FROM t_del;
ROLLBACK;
SELECT COUNT(*) AS del_after_rollback FROM t_del;
```

实际运行输出：

```text
del_in_tx: 0
del_after_rollback: 3
```

执行顺序：开启事务，删除全部 3 行，此时查询是 0 行；执行 `ROLLBACK` 后，3 行又回来了。原因是 InnoDB 会为 `DELETE` 记录**撤销日志**（undo log，用来在需要时把数据恢复到修改前的样子），回滚时按这些记录把删除的行恢复回来。`DELETE` 并不是立刻把数据从磁盘上抹掉，而是先把行标记为删除，并且保留恢复所需的信息。

**第二步：`TRUNCATE` 之后回滚**

```sql
START TRANSACTION;
TRUNCATE TABLE t_trunc;
SELECT COUNT(*) AS trunc_in_tx FROM t_trunc;
ROLLBACK;
SELECT COUNT(*) AS trunc_after_rollback FROM t_trunc;
```

实际运行输出：

```text
trunc_in_tx: 0
trunc_after_rollback: 0
```

`ROLLBACK` 之后仍然是 0 行。原因是 `TRUNCATE` 属于 DDL，执行时会隐式提交，而且它的实现方式不是逐行删除，而是丢掉原来的数据并建立一张新的空表，不会像 `DELETE` 那样为每一行保留可供回滚的撤销信息。

**第三步：自增值**

接着分别往两张表插入一行 `'d'`：

```sql
INSERT INTO t_del(name)   VALUES ('d');
INSERT INTO t_trunc(name) VALUES ('d');
SELECT 'DELETE 清空后' AS which, id, name FROM t_del WHERE name='d'
UNION ALL
SELECT 'TRUNCATE 清空后', id, name FROM t_trunc WHERE name='d';
```

实际运行输出：

```text
+--------------------+----+------+
| which              | id | name |
+--------------------+----+------+
| DELETE 清空后      |  4 | d    |
| TRUNCATE 清空后    |  1 | d    |
+--------------------+----+------+
```

`t_del` 之前插入过 1、2、3，用 `DELETE` 清空后，新行的 `id` 是 4，说明自增值没有重置。`t_trunc` 用 `TRUNCATE` 清空后，新行的 `id` 从 1 开始，说明自增值被重置了。

**第四步：`TRUNCATE` 会隐式提交之前的事务**

```sql
DELETE FROM t_del;
INSERT INTO t_del(name) VALUES ('x'),('y');
CREATE TABLE t_other (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(20));
INSERT INTO t_other(name) VALUES ('a');
START TRANSACTION;
INSERT INTO t_del(name) VALUES ('before-truncate');
SELECT COUNT(*) AS before_trunc FROM t_del;
TRUNCATE TABLE t_other;
ROLLBACK;
SELECT COUNT(*) AS after_rollback_rows FROM t_del;
```

实际运行输出：

```text
before_trunc: 3
after_rollback_rows: 3

-- 对照：同样的插入之后，事务中不执行 TRUNCATE，直接 ROLLBACK
plain_after_rollback: 4
```

执行顺序：

1. 事务开始后，往 `t_del` 插入一行 `before-truncate`，此时 `t_del` 有 3 行。
2. 在同一个事务里，对**另一张表** `t_other` 执行 `TRUNCATE`。
3. 然后执行 `ROLLBACK`。
4. 如果这个事务还能回滚，`before-truncate` 这一行应该被撤销，`t_del` 应该剩 2 行。实际结果是 3 行，说明插入已经生效了。
5. 作为对照，在前面实验结束后的数据上（此时 `t_del` 有 4 行）开启事务、插入一行，但不执行 `TRUNCATE`，直接 `ROLLBACK`，结果仍然是 4 行，说明这一行被撤销了。说明普通插入本身是可以回滚的，第四步中回滚失效是因为中间执行了 `TRUNCATE`。

这说明：`TRUNCATE` 不只是“它自己不能回滚”，它还会把**当前事务里之前尚未提交的修改一起提交掉**。所以在一个事务中间执行 `TRUNCATE` 或 `DROP`，前面的操作就不能再靠这个事务回滚了。

**第五步：触发器**

触发器（trigger）是“当表发生某种操作时，数据库自动执行的一段逻辑”。这里建了一个删除后触发器：每删除 `t_del` 的一行，就往 `audit_log` 写一条记录。

```sql
CREATE TABLE audit_log (id INT AUTO_INCREMENT PRIMARY KEY, msg VARCHAR(50));
CREATE TRIGGER t_del_ad AFTER DELETE ON t_del FOR EACH ROW
  INSERT INTO audit_log(msg) VALUES (CONCAT('deleted id=', OLD.id));

DELETE FROM t_del WHERE name='x';
SELECT COUNT(*) AS audit_after_delete FROM audit_log;
INSERT INTO t_del(name) VALUES ('x');
TRUNCATE TABLE t_del;
SELECT COUNT(*) AS audit_after_truncate FROM audit_log;
```

实际运行输出：

```text
audit_after_delete: 1
audit_after_truncate: 1
```

`DELETE` 删掉 1 行后，审计表多了 1 条记录。随后补回一行，再 `TRUNCATE` 清空 `t_del`，审计表仍然是 1 条，说明 `TRUNCATE` 没有触发这个行级删除触发器。如果业务依赖触发器记录删除日志，用 `TRUNCATE` 就会漏记。

**第六步：`DROP`**

```sql
DROP TABLE t_del;
SHOW TABLES;
```

实际运行输出：

```text
+----------------------+
| Tables_in_daily_1217 |
+----------------------+
| audit_log            |
| t_other              |
| t_trunc              |
+----------------------+
```

`t_del` 已经不在列表里。之后再查询 `t_del`，会报“表不存在”。

**延伸：原理上为什么 `TRUNCATE` 更快**

- `DELETE` 不加 `WHERE` 清空大表时，存储引擎要逐行处理：给行加锁、写撤销日志、维护索引。行越多，工作量越大，事务越大，占用的撤销空间也越多。
- InnoDB 的 `TRUNCATE TABLE` 通常是删除原来的表空间并重新创建，相当于直接换成一张空表，不逐行处理，所以大表清空时通常明显更快。
- 代价是：不能按条件删除，不能回滚，不触发删除触发器。

**延伸：权限和限制**

- `DELETE` 需要这张表的 `DELETE` 权限。
- `TRUNCATE TABLE` 在 MySQL 中需要 `DROP` 权限，因为它本质上接近“删表再重建”。
- 如果一张表被其他表的**外键**（foreign key，用来保证两张表之间数据关联有效的约束）引用，`TRUNCATE` 可能会失败。不同版本的处理细节不完全一样，实际使用前要在测试环境确认。
- `DELETE` 可以配合 `LIMIT` 分批删除，例如每次删 1000 行，减少一次锁住大量行、产生大事务的风险。`TRUNCATE` 不能分批。

**边界**

- 上面关于回滚的结论针对 **InnoDB**。现在 MySQL 默认存储引擎是 InnoDB。
- “`TRUNCATE` 不能回滚”不等于“任何情况下都绝对找不回”。如果有备份和 binlog（记录数据变更的二进制日志），可以通过备份恢复再重放日志来找回某个时间点的数据。但这属于数据恢复流程，不是在当前事务里执行 `ROLLBACK`。
- 即使是 `DELETE`，如果执行前没有开启事务，或者连接处于自动提交模式（默认每条语句执行完就自动提交），执行完就已经提交了，不能再用 `ROLLBACK` 撤销。
- 在事务中执行 `DELETE` 删除大量行，会持有这些行的锁，直到事务结束。长事务会影响其他修改这些数据的请求。
- 生产环境执行清空或删表前，要确认库名、表名和环境，先备份，并尽量先在从库或测试库验证。

**教学示例：清理临时统计表时，把同一事务里前面的修改一起提交了**

以下是教学示例。

背景：一个定时任务负责每天重新生成“临时统计表”。代码的设计是：在一个事务里，先更新正式统计表，再清空临时统计表，最后写入新的临时数据。开发时为了快，清空临时表用了 `TRUNCATE TABLE tmp_stat`。

按发生顺序：

1. 任务开启事务，更新正式统计表中的一部分数据。
2. 执行 `TRUNCATE TABLE tmp_stat`。这一步隐式提交了当前事务，前面更新正式统计表的操作已经生效。
3. 写入新的临时数据时出错，代码捕获异常并执行 `ROLLBACK`。
4. 开发者以为回滚会把正式统计表恢复到任务开始前，但实际上前面的更新已经提交，回滚不起作用。
5. 结果是正式统计表处于“更新了一半”的状态，临时表也被清空，第二天报表数字对不上。

处理思路：

1. 先确认事务边界：检查代码里是否在事务中间执行了 `TRUNCATE`、`DROP`、`ALTER` 这类会隐式提交的语句。
2. 如果需要在事务中清空并且保留回滚能力，可以改用 `DELETE FROM tmp_stat`。临时表数据量不大时，这样通常可以接受。
3. 如果临时表很大、确实需要 `TRUNCATE`，就把 `TRUNCATE` 和需要回滚保护的业务更新拆开，不要放在同一个需要整体回滚的事务里；或者使用“写入新表，完成后改名切换”的方式，避免先清空再写。
4. 增加任务失败后的校验：检查正式统计表和临时表的数据是否完整，发现不一致时报警，而不是默认回滚一定成功。

**两年经验口径**

> DELETE 是 DML，可以加 WHERE 删除部分行，在 InnoDB 事务里可以通过 undo log 回滚，会触发行级删除触发器，删除全部行后自增值通常继续增长。TRUNCATE 是 DDL，只能清空整张表，不能回滚，会隐式提交当前事务，会重置自增值，也不会触发行级删除触发器，大表清空通常比 DELETE 快。DROP 会把表结构和数据一起删掉。实际工作中，我会避免在需要整体回滚的事务里执行 TRUNCATE 或 DROP；清空大表时如果用 DELETE，会考虑分批删除，并在操作前确认环境和备份。

### 3. Vue3：动态组件 `<component :is="...">` 是什么？切换标签页时，为什么组件里填的内容会丢？`<keep-alive>` 包住动态组件后发生了什么变化？

**这是什么**

- **组件**（component）：页面上可以重复使用的一块界面，连同它的数据和逻辑。比如“基本信息表单”“订单列表”“操作日志”可以分别是一个组件。
- **标签页**（tab）：页面上方的几个按钮，点哪个就显示哪一块内容。比如用户详情页有“基本信息”“订单”“日志”三个标签。
- **动态组件**：Vue 提供的一个特殊标签 `<component :is="...">`。普通组件标签写死了显示哪个组件，比如 `<TabA />`；动态组件的 `is` 决定“现在显示哪个组件”，`is` 的值可以随着数据变化。
- **`is`**：绑定要显示的组件。它可以是组件对象，也可以是已经注册的组件名字符串。
- **挂载**（mount）与**卸载**（unmount）：挂载是组件被创建并放到页面上；卸载是组件从页面上移除，它内部的状态默认也会一起丢掉。
- **缓存**：把暂时不显示的组件保留下来，而不是销毁。下次再显示时，直接用之前保存的那一份。

**为什么需要动态组件**

如果不用动态组件，标签页切换通常要写多个 `v-if`：

```vue
<TabA v-if="current === 'TabA'" />
<TabB v-else-if="current === 'TabB'" />
<TabC v-else-if="current === 'TabC'" />
```

标签少时这样写没问题。标签多了以后，条件会越写越长。动态组件把“显示哪个”交给一个变量：

```vue
<component :is="current" />
```

`current` 是 `'TabA'` 就显示 TabA，变成 `'TabB'` 就显示 TabB。代码更短，也更容易根据后端返回的配置决定显示哪个组件。

**简明回答**

- `<component :is="xxx">` 用来在同一个位置，根据 `xxx` 的值渲染不同的组件。
- `xxx` 可以是：
  - 组件名字符串，例如已经注册的 `'TabA'`；
  - 组件对象本身，例如导入进来的组件；
  - 在 DOM 模板中，也可以是原生 HTML 标签名，例如 `'div'`。
- 当 `is` 从一个组件变成另一个组件时，默认情况下，旧组件会被**卸载**，新组件会被**创建并挂载**。旧组件里用户输入的内容、滚动位置、临时状态，默认不会保留。
- 如果希望切走再切回来时保留状态，可以用 `<keep-alive>` 包住动态组件。被缓存的组件切走时不会卸载，而是进入**停用**（deactivated）状态；再切回来时进入**激活**（activated）状态。

**延伸：一段实际运行过的代码**

下面的页面在测试环境用 Vue 3.5 和无头 Chrome 实际运行过。页面上放了两组动态组件：一组是普通动态组件，另一组被 `<keep-alive>` 包住。两个子组件都会在挂载、卸载、激活、停用时记录一条日志。

```html
<div id="app"></div>
<script src="./vue.global.js"></script>
<script>
const log = [];
const make = (name) => ({
  name,
  props: ['label'],
  setup() {
    Vue.onMounted(() => log.push(name + ' mounted'));
    Vue.onUnmounted(() => log.push(name + ' unmounted'));
    Vue.onActivated(() => log.push(name + ' activated'));
    Vue.onDeactivated(() => log.push(name + ' deactivated'));
  },
  template: '<p>{{ label }}</p>'
});
const TabA = make('TabA');
const TabB = make('TabB');
const app = Vue.createApp({
  components: { TabA, TabB },
  data() { return { current: 'TabA', cached: 'TabA' }; },
  template: `
    <div>
      <component :is="current" label="普通动态组件"></component>
      <keep-alive>
        <component :is="cached" label="被 keep-alive 包住"></component>
      </keep-alive>
    </div>`
});
const vm = app.mount('#app');
```

输入：初始时 `current` 和 `cached` 都是 `'TabA'`。然后把两个值都改成 `'TabB'`，再都改回 `'TabA'`。

执行顺序与实际运行输出：

```text
初始: TabA mounted | TabA mounted | TabA activated
切到 TabB: TabA mounted | TabA mounted | TabA activated | TabA unmounted | TabB mounted | TabA deactivated | TabB mounted | TabB activated
切回 TabA: TabA mounted | TabA mounted | TabA activated | TabA unmounted | TabB mounted | TabA deactivated | TabB mounted | TabB activated | TabB unmounted | TabA mounted | TabB deactivated | TabA activated
```

按发生顺序解释：

1. **初始**：普通的 TabA 挂载一次，被 `keep-alive` 包住的 TabA 也挂载一次，并且触发了 `activated`。所以开头有两次 `TabA mounted` 和一次 `TabA activated`。`activated` 只会在 `keep-alive` 缓存的组件上触发。
2. **切到 TabB**：
   - 普通动态组件：出现 `TabA unmounted`，然后 `TabB mounted`。说明旧组件被销毁，新组件重新创建。
   - 被缓存的动态组件：出现 `TabA deactivated`，然后 `TabB mounted`、`TabB activated`。没有出现被缓存的 TabA 的 `unmounted`，说明它只是被停用，实例还保留着。
3. **切回 TabA**：
   - 普通动态组件：出现 `TabB unmounted`，然后 `TabA mounted`。TabA 是**重新创建**的，之前的内部状态不会自动回来。
   - 被缓存的动态组件：出现 `TabB deactivated`，然后 `TabA activated`。这里**没有**新的 `TabA mounted`，说明用的是之前缓存的 TabA，而不是重新创建。

最后页面上显示的文字是：

```text
普通动态组件被 keep-alive 包住按钮阻止
```

（“按钮”“阻止”是页面上另外两个按钮的文字，与本题无关。）

**延伸：`is` 传组件对象时要注意什么**

在 `<script setup>` 或使用构建工具的项目中，经常直接导入组件对象：

```vue
<script setup>
import { shallowRef } from 'vue'
import TabA from './TabA.vue'
import TabB from './TabB.vue'

const tabs = { TabA, TabB }
const current = shallowRef(TabA)
</script>

<template>
  <button @click="current = tabs.TabA">基本信息</button>
  <button @click="current = tabs.TabB">订单</button>
  <component :is="current" />
</template>
```

这里用 `shallowRef` 而不是 `ref`，原因是：`ref` 会把对象变成深层响应式代理，而组件对象本身不需要被深层代理。把组件对象放进深层响应式对象里，可能带来额外开销，开发环境还可能出现 Vue 的提示。`shallowRef` 只关心“这个变量指向哪个组件”有没有变化，不深入代理组件对象内部。用字符串组件名时没有这个问题。

另外，如果使用的是**直接在浏览器里运行的 DOM 模板**（没有经过构建工具编译），模板里的标签名会被当作 HTML 处理，大小写不敏感。这时用字符串 `is="TabA"` 可能匹配不到，改用组件对象更稳妥。上面的实际运行代码使用的是 `components` 选项注册组件，并用字符串切换。

**延伸：`keep-alive` 的常用参数**

- `include`：只缓存名字匹配的组件。
- `exclude`：不缓存名字匹配的组件。
- `max`：最多缓存多少个组件实例。超过后，会移除最久没有被访问的那个，类似 LRU（最近最少使用）的思路。

被缓存的组件切走时触发 `onDeactivated`，切回来时触发 `onActivated`。如果某个页面每次显示时都需要刷新数据，可以把刷新逻辑放在 `onActivated` 里，而不是只放在 `onMounted` 里，因为缓存命中时不会再次挂载。

**对比：动态组件、`v-if`、路由**

| 方式 | 适合场景 | 切换时默认行为 |
| --- | --- | --- |
| 多个 `v-if` / `v-else-if` | 两三个固定分支 | 不显示的组件会被卸载 |
| `<component :is>` | 同一位置在多个组件之间切换，或由配置决定显示哪个 | `is` 改变后，旧组件默认卸载 |
| `<keep-alive>` + 动态组件 | 切换后要保留表单内容、滚动位置、已加载的数据 | 切走时停用并缓存，切回时激活 |
| 路由切换页面 | 不同页面、不同 URL | 默认进入新页面组件；也可以配合 `keep-alive` 缓存路由页面 |

**边界**

- `keep-alive` 保留的是组件实例和它的状态，不等于数据永远是最新的。缓存页面再次显示时，如果后台数据已经变了，需要在 `onActivated` 里决定是否重新请求。
- 缓存太多组件会占用更多内存。可以用 `max` 限制数量，或者只缓存确实需要保留状态的页面。
- 动态组件切换时，如果传给组件的属性也要跟着变，属性仍然通过普通的 props 传递，例如上面代码里的 `label`。
- 组件名用于 `include` / `exclude` 匹配。使用 `<script setup>` 时，组件名的推断方式和文件名有关；如果匹配不上，要检查组件是否有明确的名字。
- 不要把“隐藏”和“缓存”混为一谈。`v-show` 只是用 CSS 隐藏元素，组件不会卸载；动态组件切换默认会卸载旧组件。

**教学示例：编辑用户资料时切换标签，已填写的内容丢失**

以下是教学示例。

背景：后台的用户编辑页有“基本信息”和“扩展信息”两个标签。运营人员在“扩展信息”里填写了一段备注，还没保存，临时切到“基本信息”核对手机号，再切回“扩展信息”，发现刚才填的备注不见了。

按发生顺序：

1. 页面用 `<component :is="currentTab">` 切换两个标签组件。
2. 在“扩展信息”里输入备注，内容保存在这个组件自己的响应式数据里。
3. 切换到“基本信息”时，`is` 变成基本信息组件。“扩展信息”组件被卸载，它内部保存的备注也随之丢失。
4. 再切回“扩展信息”时，组件重新创建，数据恢复为初始值或重新从接口加载的值，所以备注为空。
5. 运营人员以为是保存失败，实际上内容根本还没有提交，只是组件被重建了。

处理思路：

1. 如果需求是“切换标签时保留未保存的输入”，可以用 `<keep-alive>` 包住动态组件。
2. 如果两个标签的数据本来就属于同一份编辑表单，也可以把表单数据提升到父组件或 Pinia 中保存，子组件只负责展示和修改这份共享数据。这样即使子组件被卸载，数据仍在父组件里。
3. 对于重要的长表单，可以在离开页面前增加未保存提醒，避免误关页面。
4. 修复后要验证：切换标签后内容是否保留；保存成功后再次进入页面是否显示最新数据；缓存页面再次激活时是否需要刷新。

**两年经验口径**

> 动态组件是用 component 标签配合 is 来决定当前位置渲染哪个组件，适合标签页或者根据配置切换组件。is 可以是组件名，也可以是组件对象；传组件对象时通常用 shallowRef，避免组件被深层响应式代理。默认情况下，is 切换后旧组件会卸载，内部状态会丢失。需要保留状态时，用 keep-alive 包住动态组件，切走时触发 deactivated，切回时触发 activated，不会重新 mounted。实际项目里，我会根据是否需要保留未保存内容，决定用 keep-alive，或者把表单数据放到父组件统一管理。

### 4. Java 基础：Java 序列化是什么？为什么需要它？`serialVersionUID` 是干什么的？`transient` 和 `static` 字段会被序列化吗？序列化有哪些安全风险？

**这是什么**

- **对象**（object）：程序运行时，内存里的一份数据，比如一个用户对象，里面有姓名、密码等字段。程序一结束，内存里的对象就没了。
- **序列化**（serialization）：把内存里的对象转换成一串**字节**（byte，计算机存储数据的最小单位之一）。这串字节可以保存到文件，也可以通过网络发送。
- **反序列化**（deserialization）：把这串字节重新还原成内存里的对象。
- **`Serializable`**：Java 提供的一个接口。一个类实现了它，才表示“这个类的对象允许被 Java 自带的序列化机制处理”。它本身没有方法，只是一个标记。
- **`serialVersionUID`**：序列化版本号。它是一个 `long` 类型的数字，用来判断“写入时的类”和“读取时的类”是不是同一个版本。
- **`transient`**：字段修饰符。被它修饰的实例字段，默认不会被 Java 原生序列化写入字节流。
- **`static`**：静态字段属于类本身，不属于某一个对象。Java 原生序列化保存的是对象的实例数据，不保存静态字段。

**为什么需要它**

程序里的对象只存在于当前进程的内存中。有些场景需要把对象“带走”：

1. **保存到文件**：程序关闭后，下次启动再把对象读回来。
2. **通过网络传输**：一个 Java 服务把对象发给另一个 Java 服务。
3. **放入缓存或会话**：有些框架会把对象序列化后存起来，之后再还原。

不过要注意：现在前后端交互、服务之间传输数据，更常用 JSON 这类文本格式。Java 原生序列化并不是唯一选择，而且有安全风险。面试问它，重点通常是原理、版本号、哪些字段不会被保存，以及为什么要谨慎使用。

**简明回答**

- Java 序列化是把对象转换成字节序列，反序列化是把字节序列还原成对象。
- 类需要实现 `java.io.Serializable` 接口。序列化常用 `ObjectOutputStream`，反序列化常用 `ObjectInputStream`。
- 建议显式声明 `serialVersionUID`。如果类的结构发生变化，并且版本号不一致，反序列化时可能抛出 `InvalidClassException`。
- `transient` 修饰的实例字段不会被默认序列化，反序列化后是该类型的默认值，例如引用类型是 `null`，`int` 是 0，`boolean` 是 `false`。
- `static` 字段不会作为对象的一部分被序列化。反序列化后看到的静态字段值，是当前运行环境中这个类的静态字段值。
- 反序列化得到的是一个**新对象**，不是原来那个对象本身。
- 如果对象的某个字段引用了另一个对象，被引用的类通常也需要可序列化，否则可能抛出 `NotSerializableException`。
- 不要反序列化不可信来源的数据。恶意构造的字节流可能触发危险的调用链。

**延伸：一段实际运行过的代码**

下面的代码在测试环境用 JDK 21 实际运行过。

```java
static class User implements Serializable {
    private static final long serialVersionUID = 1L;
    String name;
    transient String password;
    static String tag = "v1";
    User(String n, String p) { name = n; password = p; }
}

User u = new User("mike", "secret123");
byte[] bytes = write(u);                 // 用 ObjectOutputStream 写成字节
System.out.println("1) 序列化后的字节数: " + bytes.length);
User.tag = "v2";                         // 序列化之后修改静态字段
User back = (User) read(bytes);          // 用 ObjectInputStream 还原
System.out.println("2) 反序列化 name=" + back.name
    + ", password=" + back.password
    + ", tag=" + User.tag);
System.out.println("3) 新对象和原对象是同一个吗: " + (back == u));
```

输入：一个 `User` 对象，`name` 是 `mike`，`password` 是 `secret123`，静态字段 `tag` 初始是 `v1`。

执行顺序：

1. 创建用户对象，此时密码字段有值。
2. 把对象写入字节数组。`password` 被 `transient` 修饰，所以不会写入；`tag` 是静态字段，也不会作为这个对象的数据写入。
3. 序列化完成后，把静态字段 `tag` 改成 `v2`。
4. 从字节数组反序列化，得到一个新的 `User`。
5. 打印新对象的字段，并比较它和原对象是不是同一个对象。

实际运行输出：

```text
1) 序列化后的字节数: 71
2) 反序列化 name=mike, password=null, tag=v2
3) 新对象和原对象是同一个吗: false
```

结果说明：

- `name` 被保存并还原了。
- `password` 还原后是 `null`，因为 `transient` 字段没有被写入。
- `tag` 是 `v2`，不是序列化时的 `v1`。这说明还原出来的对象读取的是当前类的静态字段，而不是序列化时保存下来的值。
- `back == u` 是 `false`，说明反序列化创建的是新对象。

**延伸：`serialVersionUID` 不一致会怎样**

测试里准备了两个版本的 `Order` 类。写入文件时，类里声明的是：

```java
private static final long serialVersionUID = 1L;
```

读取时，换成另一个版本的 `Order`，其中版本号改成了：

```java
private static final long serialVersionUID = 2L;
```

并且这个版本多了一个 `status` 字段。

实际运行输出：

```text
写入 order.bin，写入时 Order 的 serialVersionUID = 1
--- 用写入时的类读取
读取成功，orderNo=NO-20261217-1
--- 用 serialVersionUID 改成 2 的类读取
读取失败: java.io.InvalidClassException
  Order; local class incompatible: stream classdesc serialVersionUID = 1, local class serialVersionUID = 2
```

按发生顺序：

1. 用版本号为 1 的 `Order` 把对象写入 `order.bin`。字节流里会记录这个版本号。
2. 用同一个版本的类读取，版本号一致，读取成功。
3. 用版本号为 2 的类读取同一份文件，Java 发现字节流里的版本号是 1，本地类的版本号是 2，于是抛出 `InvalidClassException`。

如果类没有显式声明 `serialVersionUID`，Java 会根据类名、字段、方法等信息自动计算一个。这样即使只是改了一个看起来无关的方法，自动计算出的版本号也可能变化，导致以前保存的数据读不出来。所以需要长期保存或跨版本传输的类，通常显式写上版本号。

版本号相同，也不代表任何修改都兼容。增加字段、删除字段、修改字段类型时，还要考虑序列化的兼容规则。版本号一致只是先通过版本检查，不代表字段变化一定能正确还原。

**延伸：没有实现 `Serializable`**

测试中尝试序列化一个没有实现 `Serializable` 的对象，实际输出是：

```text
5) 序列化没有实现 Serializable 的对象: NotSerializableException: SerialDemo$$Lambda/0x00007f3a74009000
```

这说明：Java 原生序列化要求对象所属的类实现 `Serializable`，否则会抛出 `NotSerializableException`。如果一个可序列化对象内部引用了不可序列化的对象，也可能在序列化这个字段时失败。

**对比：Java 原生序列化、JSON、其他二进制序列化**

| 方式 | 数据形式 | 特点 | 常见用途 |
| --- | --- | --- | --- |
| Java 原生序列化 | 二进制字节 | 和 Java 类强绑定，有版本号和安全风险 | 一些老系统、Java 内部机制 |
| JSON | 文本 | 人能直接阅读，跨语言，字段名清楚 | 前后端接口、服务之间传数据 |
| Protobuf 等二进制格式 | 二进制 | 体积较小，需要预先定义数据结构，可跨语言 | 对体积和性能敏感的服务通信 |

JSON 不是 Java 原生序列化。平时说“把对象转成 JSON”，通常是用 Jackson 这类库做对象和 JSON 之间的转换，它不要求类实现 `Serializable`。

**边界**

- `transient` 只影响 Java 原生序列化的默认行为。换成 JSON 库时，是否忽略字段取决于这个库的注解和配置，不能直接认为 `transient` 一定生效。
- 静态字段不被序列化，不代表静态字段没有值。它的值由类当前的状态决定。
- 父类如果没有实现 `Serializable`，子类序列化时，父类中的字段不会按子类的方式自动保存；反序列化时会调用父类的无参构造方法来初始化父类部分。设计可序列化的继承结构时要特别注意。
- 反序列化默认不会像普通 `new` 那样调用这个可序列化类自己的构造方法。对象是根据字节流中的信息创建的。因此，构造方法里做的校验或初始化，反序列化时不一定会执行。
- 单例对象如果被序列化再反序列化，可能得到新对象，从而破坏“只有一个实例”的约定。需要额外处理，例如提供 `readResolve` 方法返回原来的单例。

**安全风险**

反序列化会根据字节流里的类名和数据创建对象，并可能调用某些类的特定方法。如果程序接受不可信的字节流，攻击者可能构造特殊数据，让程序在还原对象的过程中执行原本不该执行的逻辑。因此：

- 不要把 Java 原生反序列化暴露给外部不可信输入。
- 对外接口优先使用 JSON 等格式，并对输入做校验。
- 如果必须使用 Java 原生反序列化，要限制允许还原的类，例如使用 Java 的序列化过滤机制。

**教学示例：发布新版本后，缓存里的旧对象读取失败**

以下是教学示例。

背景：一个系统把用户会话对象用 Java 原生序列化后存入缓存。某次发布修改了会话类，开发人员顺手改了 `serialVersionUID`，或者没有显式声明版本号，导致版本号自动变化。

按发生顺序：

1. 发布前，用户登录，会话对象按旧版本写入缓存。
2. 发布新版本后，服务重启，但缓存里仍然保留着旧的字节数据。
3. 用户继续访问，服务从缓存读取会话并反序列化。
4. 新代码里的类版本号和字节流中的版本号不一致，抛出 `InvalidClassException`。
5. 表现可能是部分用户突然需要重新登录，或者接口报错。只看新写入的数据时，问题不一定能复现。

处理思路：

1. 查看异常信息，确认是不是 `serialVersionUID` 不一致。上面的实际报错里会同时写出字节流中的版本号和本地类的版本号。
2. 如果这次修改本来应该兼容，并且版本号是被无意改掉的，可以恢复原来的版本号，再验证旧数据能否读取。
3. 如果类结构变化本身不兼容，就要评估旧缓存能否清理或让用户重新登录，不能只改版本号掩盖字段不兼容。
4. 对会话、缓存这类数据，评估是否改用 JSON 等更容易兼容和排查的格式。
5. 发布前，用上一版本写入的样本数据，在新版本里做一次读取验证。

**两年经验口径**

> Java 序列化是把对象转换成字节序列，方便保存或传输；反序列化是把字节还原成对象。类要实现 Serializable。serialVersionUID 用来校验版本，不一致时可能抛 InvalidClassException，所以通常显式声明。transient 字段和 static 字段不会按普通实例字段保存，transient 字段还原后是默认值。反序列化得到的是新对象，而且不会按普通 new 的方式执行构造方法。Java 原生序列化和 JSON 不同，也不要反序列化不可信数据。实际项目中，我会特别注意缓存或会话里保存的对象在类升级后是否还能读取。

## 今天动手

今天是第 7 周第 2 天，继续做综合错题与高频题轮换。动手练习放在本机或一次性的测试环境里做，不要在生产库上执行删除或清空表，也不要反序列化来源不明的数据。

如果本机能运行 Java，可以写一个线程，启动前打印它的状态，启动后让它调用 `wait()`，再观察被 `notify()` 之后、重新抢锁之前是否出现 `BLOCKED`。然后在 `synchronized` 里调用 `sleep()`，让另一个线程尝试获取同一把锁，确认睡眠期间锁没有释放。最后准备一个只有一个元素的队列和两个等待线程，分别用 `if` 和 `while` 包住 `wait()`，观察用 `if` 时第二个线程会不会拿到 `null`。

如果本地有 MySQL 或 MariaDB 测试库，可以建两张带自增主键的表，分别在事务里执行 `DELETE` 和 `TRUNCATE`，再执行 `ROLLBACK`，对比数据是否恢复。清空后各插入一行，观察自增值从几开始。再给表加一个删除触发器，分别执行 `DELETE` 和 `TRUNCATE`，看审计记录有没有增加。口头说明为什么事务中间不要随意执行会隐式提交的 DDL。

如果本地有 Vue3 项目，可以写两个简单的标签组件，用 `<component :is="current">` 切换，在其中一个组件里放一个输入框。输入内容后切走再切回来，观察内容是否还在。然后用 `<keep-alive>` 包住动态组件，再试一次，并分别在 `onMounted`、`onUnmounted`、`onActivated`、`onDeactivated` 里打印日志，对照今天的运行结果。

最后写一个实现了 `Serializable` 的类，给其中一个字段加上 `transient`，再加一个静态字段。序列化到字节数组后修改静态字段，再反序列化，观察 `transient` 字段是否变成默认值、静态字段显示的是哪一次的值。然后把 `serialVersionUID` 改成另一个数字，再读取之前保存的数据，观察是否抛出 `InvalidClassException`。
