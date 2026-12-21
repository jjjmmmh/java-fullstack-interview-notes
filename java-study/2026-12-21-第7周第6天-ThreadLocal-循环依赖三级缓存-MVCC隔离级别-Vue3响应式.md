# 2026-12-21 第 7 周第 6 天：ThreadLocal、循环依赖三级缓存、MVCC 隔离级别、Vue3 响应式

今天是 **12 月 21 日，第 7 周第 6 天**。四周冲刺结束后，现在处于综合错题与高频题轮换阶段。避开最近几天刚讲过的原题（12 月 19 日的泛型擦除、联合索引最左前缀、MyBatis 防注入、Vue3 监听器；12 月 20 日的动态代理、JVM 溢出排查、缓存双写一致、Linux 网络排查），今天安排四道 2 年经验 Java 全栈面试里几乎必问、而且最容易被追问底层细节的核心题：

1. **Java 并发与 JVM 联动**：`ThreadLocal` 是什么、底层怎么存数据的？为什么容易发生内存泄漏？在线程池里用为什么会「串数据」？
2. **Spring 核心底层**：Spring Bean 的循环依赖是什么？Spring 为什么用「三级缓存」而不是两级缓存来解决？哪几种循环依赖 Spring 解决不了？
3. **MySQL 事务核心**：MySQL InnoDB 的四种事务隔离级别是什么？默认的「可重复读（RR）」靠 MVCC（多版本并发控制）怎么做到不加锁也能读到一致快照？它能完全解决幻读吗？
4. **Vue3 响应式核心**：Vue3 里 `ref` 和 `reactive` 有什么区别？底层 `Proxy` 响应式是怎么触发页面更新的？为什么解构 `reactive` 对象会丢失响应式？

---

## 第 1 题：`ThreadLocal` 是什么、底层怎么存数据的？为什么容易发生内存泄漏？在线程池里用为什么会「串数据」？

### 一、标准答（先是什么、为什么）

**1. 先用大白话讲清楚几个 JVM 和并发基础术语**
- **线程（Thread）**：程序里同时干活的「工人」。Spring Boot 收到多个用户请求时，Tomcat 会派不同的线程同时处理，避免所有人排成一队等。
- **栈（Stack）和堆（Heap）**：
  - **栈**：每个线程私有的「小记事本」，用来放当前正在执行的方法里的**局部变量**（比如方法里写的 `int a = 1;` 或对象的引用地址）。方法一执行完，这页记事本就自动撕掉。
  - **堆**：所有线程共享的「大仓库」，你在代码里 `new` 出来的对象本体（比如 `new User()`）都放在堆里。
- **GC（Garbage Collection，垃圾回收）**：JVM（Java 虚拟机）自带的「保洁阿姨」。它会定期检查堆里的对象，如果一个对象没有任何地方再指着它（不可达），就会把它占用的内存收回来。
- **强引用（Strong Reference）和弱引用（Weak Reference）**：
  - **强引用**：我们平时写 `User u = new User();` 就是强引用。只要 `u` 还指着这个对象，就算内存爆了，GC 也绝不敢回收它。
  - **弱引用**：用 `WeakReference` 包起来的引用。意思是「我只是顺便记一下它，如果外面没有强引用指着它，下一次 GC 只要扫到它，不管内存够不够，直接回收」。
- **内存泄漏（Memory Leak）**：一块已经不再使用的内存，因为还被人偷偷「强引用」着，导致 GC 收不回来。越积越多，最后把堆内存撑爆，报 `OutOfMemoryError`。

**2. `ThreadLocal` 是什么、为什么需要它**
- **是什么**：`ThreadLocal` 叫「线程局部变量」。它让你声明一个变量，但**每个线程访问它时，读写的都是自己线程专属的那一份副本**，线程之间互不干扰。
- **为什么需要**：比如用户登录后，后端在拦截器里解析出当前用户的 `userId` 和租户 `tenantId`。接下来从 Controller → Service → DAO 要调七八层方法，如果每层方法都把 `userId` 当参数一层层传下去，代码会非常丑陋；如果存成全局变量（`static`），多个用户并发请求又会互相覆盖。用 `ThreadLocal` 存在当前线程里，同一条请求链路上的任何方法随时 `get()` 就能拿到当前用户的 `userId`，既不用层层传参，又不会跟别的线程冲突。

**3. 一句话标准结论**
- **底层怎么存**：数据并不是存在 `ThreadLocal` 对象自己里面，而是存在**每个 `Thread`（线程）对象自己的 `threadLocals` 字段（类型是 `ThreadLocalMap`）里**，其中 **Key 是 `ThreadLocal` 对象本身（弱引用），Value 是你存的业务数据（强引用）**。
- **为什么会内存泄漏**：当外部不再持有 `ThreadLocal` 的强引用时，GC 会把 Map 里的 Key（弱引用）回收掉变成 `null`，但 Value 依然被 `Thread -> ThreadLocalMap -> Entry -> Value` 这条强引用链拉着。如果这个线程一直不销毁（比如线程池里的核心线程），又不主动调 `remove()`，Value 就会一直占着内存收不回来。
- **线程池里为什么会串数据**：线程池为了省资源，处理完请求 A 后**不会销毁线程**，而是把同一个线程拿去处理请求 B。如果请求 A 用完 `ThreadLocal` 没调 `remove()`，请求 B 复用了这个线程，就会直接读到请求 A 留下的旧数据（比如读成上一个用户的身份）。

---

### 二、延伸（步骤、原理、对比和边界）

**1. 底层数据结构与读写步骤**
来看一段最常见的上下文工具类代码：

```java
public class UserContext {
    // 1. 定义一个静态 ThreadLocal，它相当于“储物柜的钥匙编号”
    private static final ThreadLocal<Long> USER_ID_HOLDER = new ThreadLocal<>();

    public static void setUserId(Long userId) {
        USER_ID_HOLDER.set(userId); // 关键行 A：写入当前线程的 Map
    }

    public static Long getUserId() {
        return USER_ID_HOLDER.get(); // 关键行 B：从当前线程的 Map 读出
    }

    public static void clear() {
        USER_ID_HOLDER.remove(); // 关键行 C：必须清理，防止泄漏和串数据
    }
}
```

- **输入与执行顺序**：
  1. 假设线程 T1 收到用户 1001 的请求，拦截器调用 `UserContext.setUserId(1001L)`。
  2. 关键行 A `USER_ID_HOLDER.set(1001L)` 内部执行三步：
     - 先调用 `Thread.currentThread()` 拿到当前线程对象 T1；
     - 取出 T1 身上的成员属性 `T1.threadLocals`（类型是 `ThreadLocalMap`，第一次用时为 `null`，会现场创建一个数组容量默认 16 的 `Entry[]`）；
     - 用 `USER_ID_HOLDER` 作为 Key、`1001L` 作为 Value，算一个哈希槽位放进 `Entry[]` 里。
  3. 关键行 B `get()` 同样先拿当前线程 T1，再去 `T1.threadLocals` 里按 `USER_ID_HOLDER` 找到对应 `Entry`，返回 `1001L`。
  4. 请求结束前（如拦截器的 `afterCompletion` 或 `finally` 块），必须执行关键行 C `remove()`，把 T1 的 `ThreadLocalMap` 里这个 `Entry` 删掉。
- **输出**：线程 T1 整个调用链中都能拿到 `1001L`，同时线程 T2 存的 `1002L` 在 `T2.threadLocals` 里，完全隔离。

**2. 关键设计追问：为什么 Key 要设计成弱引用？如果设计成强引用会怎样？**
- 假设你在某个方法里临时 `new ThreadLocal<>()`（非 `static`），方法执行完，栈上指向这个 `ThreadLocal` 的变量没了。
  - **如果 Key 是强引用**：就算外部没人用这个 `ThreadLocal` 了，只要线程还活着，`Thread -> ThreadLocalMap -> Entry -> Key(ThreadLocal)` 和 `Value` 两条线都是强引用，**Key 和 Value 两个都永远无法回收**。
  - **Key 改成弱引用后**：外部没人指着 `ThreadLocal` 时，下一次 GC 至少能把 Key 回收掉，`Entry.get()` 变成 `null`。而且 `ThreadLocalMap` 在后续执行 `set()`、`get()`、`remove()` 时，顺路扫描到 `key == null` 的脏 `Entry`，会帮着把它的 Value 也置为 `null` 释放掉（这叫启发式清理）。
- **边界**：弱引用只是「多加一层兜底」，**不能彻底解决内存泄漏**！因为：（1）平时 `ThreadLocal` 多声明为 `private static final`，它本身一直被类静态变量强引用，Key 根本不会被回收；（2）就算 Key 变成 `null`，只要这个线程之后不再调用 `set/get/remove`，顺路清理就不会触发，Value 依然泄漏。**唯一可靠的做法永远是在 `finally` 里显式调用 `remove()`。**

**3. 哈希冲突怎么解决（和 `HashMap` 对比）**
- `HashMap` 发生哈希冲突时用的是**拉链法**（数组 + 链表/红黑树）。
- `ThreadLocalMap` 用的是**开放地址法（线性探测）**：算出的数组下标如果已经被别人占了，就往后找下一个空槽位（`index + 1`）放进去。原因是每个线程里的 `ThreadLocal` 数量通常很少，开放地址法省去了链表节点的额外对象开销，内存更紧凑。

**4. 父子线程与异步线程池的边界**
- 普通 `ThreadLocal` **不能**自动把值传给子线程（比如方法里新开线程或扔进 `@Async` / `CompletableFuture` 线程池）。
- Java 自带的 `InheritableThreadLocal` 只在**创建子线程那一刻**把父线程的值拷贝一份过去；但在**线程池**里，线程是提前创建好并复用的，根本不会重新创建，所以 `InheritableThreadLocal` 在线程池场景下也会拿到旧值或丢值。
- 生产里如果要在线程池中传递上下文（如链路追踪 `traceId`、登录态），通常用阿里的 **`TransmittableThreadLocal`（TTL）** 配合装饰后的线程池，或者干脆把需要的参数（`userId`）显式放进异步任务对象里传过去。

---

### 三、业务问题教学示例（教学示例，非已核实事故，请勿当作个人项目经历）

**场景**：某后台管理系统用 `ThreadLocal` 存当前登录管理员的 `tenantId`（租户 ID），并在 MyBatis 拦截器里自动给 SQL 拼上 `WHERE tenant_id = ?` 做多租户数据隔离。

**按发生顺序看问题怎么一步步出现**：
1. 管理员 A（属于租户 10）调用「导出订单」接口。Spring MVC 拦截器的 `preHandle` 解析出 `tenantId = 10`，放进 `TenantContext`（底层是 `ThreadLocal`）。
2. 导出接口里因为参数校验没通过，直接抛了一个自定义业务异常。
3. 开发者把 `TenantContext.clear()` 写在了 Controller 方法的最后一行，而没有写在拦截器的 `afterCompletion`（或者 `try ... finally`）里。异常抛出后，Controller 最后一行代码根本没执行，`TenantContext.clear()` 被跳过。
4. Tomcat 的工作线程 `http-nio-8080-exec-12` 带着未清理的 `tenantId = 10` 回到了线程池。
5. 几秒后，一个**无需登录的公开接口**（不经过登录拦截器，所以不会覆盖 `TenantContext`）恰好被分配到了同一个线程 `exec-12`。MyBatis 拦截器从 `ThreadLocal` 里读出了残留的 `tenantId = 10`，导致本该查公共配置或全量数据的接口，莫名其妙只查出了租户 10 的数据（如果反过来是无租户接口覆盖或错用租户，甚至会造成跨租户数据越权泄露）。

**怎么处理**：
1. 凡是 `ThreadLocal.set()`，必须在同一层的 `try { ... } finally { ThreadLocal.remove(); }` 里清理；在 Web 拦截器里则必须放在 `afterCompletion`（无论 Controller 正常返回还是抛异常，`afterCompletion` 只要 `preHandle` 返回 `true` 就一定会执行）。
2. 在最外层的 `Filter`（过滤器）里再加一道兜底清理，确保请求离开 Tomcat 线程前所有上下文都被清空。
3. 涉及异步线程池的任务，不要隐式依赖 `ThreadLocal`，优先显式传递 `tenantId` 或使用 TTL 包装线程池。

---

### 四、两年经验怎么答更像实战

面试时可以按「结构 → 原因 → 避坑规范」三段来说：
> 「我在项目里常用 `ThreadLocal` 存登录用户信息和链路追踪的 `traceId`。底层它不是把值存在 `ThreadLocal` 对象里，而是存在当前 `Thread` 自己的 `ThreadLocalMap` 里，Key 是弱引用的 `ThreadLocal`，Value 是强引用。正因为 Tomcat 用线程池复用线程，如果不主动 `remove()`，不仅可能因为 Value 强引用导致内存泄漏，更常见、更致命的其实是**线程复用导致前后两个请求串数据**。所以我写上下文工具类时有两个硬习惯：第一，写入和清理成对出现，拦截器里一定把 `remove()` 放在 `afterCompletion`，业务代码里一定放 `finally`；第二，一旦开 `CompletableFuture` 或 `@Async` 异步执行，绝不直接从 `ThreadLocal` 取值，而是先在主线程取出来作为参数传进异步任务，或者用 `TransmittableThreadLocal`。」

---

## 第 2 题：Spring Bean 的循环依赖是什么？Spring 为什么用「三级缓存」而不是两级缓存来解决？哪几种循环依赖 Spring 解决不了？

### 一、标准答（先是什么、为什么）

**1. 先用大白话讲清楚几个术语**
- **Bean**：交给 Spring 容器创建、组装和管理的 Java 对象（比如标了 `@Service` 的 `OrderService`）。
- **实例化（Instantiation）和初始化（Initialization）**：
  - **实例化**：相当于盖毛坯房——只调用构造方法 `new OrderService()`，在堆内存里把对象壳子造出来，这时候里面的 `@Autowired` 属性还是 `null`。
  - **属性填充（依赖注入）**：往毛坯房里搬家具——把 `@Autowired` 标注的其它 Bean 塞进它的字段里。
  - **初始化**：精装修并验收——执行 `@PostConstruct`、`InitializingBean` 以及 **AOP 动态代理**（比如给加了 `@Transactional` 的类套上一层代理外壳）。
- **循环依赖（Circular Dependency）**：Bean A 里面 `@Autowired` 了 Bean B，同时 Bean B 里面又 `@Autowired` 了 Bean A（或者 A → B → C → A 绕一圈）。如果按最死板的顺序「必须等 B 彻底造好才能造 A，必须等 A 彻底造好才能造 B」，程序就会死循环卡死。

**2. 一句话标准结论**
- **Spring 怎么解**：对于**单例（Singleton）+ Setter/字段注入**的循环依赖，Spring 把「造毛坯房（实例化）」和「搬家具（属性填充）」拆开，在 A 刚造出毛坯房时就先「提前暴露」出去给 B 用，从而打破死循环。
- **三级缓存分别是哪三级**（都在 `DefaultSingletonBeanRegistry` 里）：
  1. **一级缓存 `singletonObjects`**：成品库。放**完全初始化好**（属性填完、代理也套好）的最终 Bean。
  2. **二级缓存 `earlySingletonObjects`**：半成品库。放**提前暴露出来的早期 Bean**（还没填完属性，但如果该类需要 AOP 代理，这里放的已经是代理对象，防止被多次创建不同代理）。
  3. **三级缓存 `singletonFactories`**：工厂库。放的是一个**对象工厂（`ObjectFactory` Lambda 表达式）**，用于在真正发生循环依赖时，按需决定是返回原始对象还是提前生成 AOP 代理对象。
- **为什么不能只用两级缓存**：核心原因是为了**兼顾 Spring AOP 代理的正常生命周期**。正常情况下（没有循环依赖），AOP 代理是在 Bean **初始化完成后**才生成的；如果去掉三级缓存，只在二级缓存直接放对象，那么要么在刚实例化完就把所有 Bean 全部提前代理（违背 Spring 生命周期设计），要么只放原始对象导致 B 注入的是没加事务的原始 A、而一级缓存里是代理 A（前后不是同一个对象，报错或事务失效）。三级缓存相当于「**延迟决定**」：平时不动，只有真撞上循环依赖时，才调工厂提前把代理造出来并放进二级缓存。

---

### 二、延伸（步骤、原理、对比和边界）

**1. 逐步拆解 A ↔ B 循环依赖的执行过程（假设 A 加了 `@Transactional` 需要 AOP 代理）**

```java
@Service
public class ServiceA {
    @Autowired
    private ServiceB serviceB;

    @Transactional
    public void doA() { /* 业务逻辑 */ }
}

@Service
public class ServiceB {
    @Autowired
    private ServiceA serviceA;
}
```

执行顺序（按 1 → 9 一步步走）：
1. Spring 开始创建 `ServiceA`：先在一、二、三级缓存找，都没有，把 `ServiceA` 标记为「正在创建中」。
2. **实例化 `ServiceA`**：调用无参构造方法造出原始毛坯对象 `rawA`（此时 `rawA.serviceB == null`）。
3. **放入三级缓存**：Spring 并不直接生成代理，而是往三级缓存 `singletonFactories` 里放一个工厂：`"serviceA" -> () -> getEarlyBeanReference("serviceA", rawA)`。
4. **给 `ServiceA` 填充属性**：发现它需要 `serviceB`，于是去容器里 `getBean("serviceB")`。
5. Spring 开始创建 `ServiceB`：实例化毛坯 `rawB`，也往三级缓存放一个 `serviceB` 的工厂，接着给 `ServiceB` 填充属性，发现它需要 `serviceA`，于是去 `getBean("serviceA")`。
6. **关键转折点**：找 `serviceA` 时，一级缓存没有、二级缓存没有，但发现 `serviceA` 正在创建中，于是查**三级缓存**，拿到了第 3 步放进去的工厂并执行它！
   - 工厂内部发现 `ServiceA` 有 `@Transactional`，于是**提前为 `rawA` 创建出 AOP 代理对象 `proxyA`**；
   - 把 `proxyA` 放进**二级缓存 `earlySingletonObjects`**，并把 `serviceA` 从三级缓存删掉（这样如果还有 `ServiceC` 也循环依赖 A，直接从二级缓存拿同一个 `proxyA`，不会造出两个代理对象）。
7. `ServiceB` 拿到了 `proxyA` 填进自己的字段里，顺利完成初始化，放进**一级缓存 `singletonObjects`**，并清掉自己在二、三级缓存的记录。
8. 回到第 4 步卡住的 `ServiceA`：它拿到了完整的 `ServiceB` 填进自己的 `rawA.serviceB`，接着做初始化（Spring 会记录 A 已经被提前代理过，所以初始化阶段**不会再重复创建代理**）。
9. 最后 Spring 去二级缓存取出之前提前造好的 `proxyA`，放到**一级缓存 `singletonObjects`** 中，清掉二级缓存。最终容器里所有人拿到的都是同一个 `proxyA`，且 `proxyA` 内部包装的 `rawA` 已经持有了完整的 `ServiceB`。

**2. 哪几种循环依赖 Spring 解决不了？（高频追问边界）**
1. **构造器注入（Constructor Injection）导致的循环依赖**：
   - 比如 `ServiceA(ServiceB b)` 和 `ServiceB(ServiceA a)`。
   - 原因：连毛坯房（实例化）都造不出来，根本走不到「放三级缓存」那一步，直接抛 `BeanCurrentlyInCreationException`。
2. **多例（`@Scope("prototype")`）Bean 的循环依赖**：
   - 原因：多例 Bean 每次 `getBean` 都要 `new` 一个全新的对象，Spring 根本不缓存它们，也就用不上三级缓存。
3. **`@Async` 等特殊后置处理器引起的循环依赖报错**：
   - 原因：`@Transactional` 对应的 `AbstractAutoProxyCreator` 实现了 `getEarlyBeanReference`，能在三级缓存提前造代理并记账；而 `@Async` 的 `AsyncAnnotationBeanPostProcessor` 没有走这一套提前暴露机制，在初始化阶段才新造了一个代理对象，导致二级缓存里提前给 B 的 `rawA` 和最终生成的 `proxyA` **不是同一个对象**，Spring 最后做一致性检查时直接抛 `BeanCurrentlyInCreationException`。
4. **Spring Boot 2.6+ 的默认开关变化**：
   - 从 **Spring Boot 2.6** 开始，官方默认**禁止循环依赖**（`spring.main.allow-circular-references=false`），启动时一旦发现循环依赖就会直接报错，倒逼开发者重构代码。

**3. 怎么彻底解决循环依赖（不要只靠调配置）**
- **治本（优先推荐）**：把 A 和 B 互相调用的公共逻辑抽到一个新的 `ServiceC`，变成 A → C、B → C，消除环路；或者用**事件机制**（`ApplicationEventPublisher`）解耦，A 发事件、B 监听事件。
- **应急方案**：在构造器参数或字段上加 `@Lazy`（让 Spring 先注入一个延迟加载的占位代理，真正调用方法时才去取目标 Bean）；或者临时开启 `spring.main.allow-circular-references=true`（仅限老项目过渡，不建议新项目用）。

---

### 三、业务问题教学示例（教学示例，非已核实事故，请勿当作个人项目经历）

**场景**：某电商项目从 Spring Boot 2.3 升级到 Spring Boot 2.7，并且代码规范要求把字段 `@Autowired` 改成构造器注入。

**按发生顺序看问题怎么出现**：
1. 原本 `OrderService`（订单服务）和 `CouponService`（优惠券服务）互相用 `@Autowired` 注入：下单时 `OrderService` 调 `CouponService.lockCoupon()` 锁券；而优惠券退回逻辑里，`CouponService` 又调了 `OrderService.getOrderStatus()` 查订单状态。
2. 升级到 Spring Boot 2.7 后，启动直接报错：`The dependencies of some of the beans in the application context form a cycle`。
3. 开发者以为改回允许循环依赖就行，于是配了 `allow-circular-references: true`；结果同事顺手按规范把两个类的字段注入改成了构造器注入，启动再次报错，因为构造器注入连三级缓存都救不了。
4. 更隐蔽的是，后来有人在 `OrderService` 上加了个 `@Async` 异步发通知的方法，即使改回字段注入，启动时又因为早期暴露的原始对象和 `@Async` 生成的代理对象不一致而报错。

**怎么处理**：
- 重新梳理模块边界：把只读的订单状态查询下沉到 `OrderQueryService`（或者直接让 `CouponService` 查只读的 `OrderMapper`），让依赖关系变成单向：`OrderService -> CouponService -> OrderQueryService`，环路彻底消失。这样既符合构造器注入规范，也不用开 `allow-circular-references`，`@Async` 也完全正常。

---

### 四、两年经验怎么答更像实战

> 「Spring 解决单例字段注入的循环依赖靠的是三级缓存：一级放成品，二级放提前暴露的半成品，三级放 `ObjectFactory` 工厂。面试常问为什么不能两级，核心是因为 **AOP 代理**：正常 Bean 是在初始化最后才生成代理的，三级缓存让 Spring 只有在真正发生循环依赖时，才通过工厂提前把代理造出来并放进二级缓存，既保证了所有依赖方拿到的是同一个代理对象，又不会让没循环依赖的 Bean 提前代理。不过在 Spring Boot 2.6 以后默认已经禁用了循环依赖，而且构造器注入、`prototype` 多例、甚至某些 `@Async` 场景三级缓存都解不了。实际开发里我遇到循环依赖，不会急着开配置放行，而是优先把公共查询逻辑下沉拆出一个下层 Service，或者用 Spring 事件解耦，应急才会考虑在一方加 `@Lazy`。」

---

## 第 3 题：MySQL InnoDB 的四种事务隔离级别是什么？默认的「可重复读（RR）」靠 MVCC 怎么做到不加锁也能读到一致快照？它能完全解决幻读吗？

### 一、标准答（先是什么、为什么）

**1. 先用大白话讲清楚几个术语**
- **事务（Transaction）**：把几条 SQL 绑成一个「要么全成功、要么全失败」的整体（比如扣余额 + 写订单，不能只扣钱不生单）。
- **并发读写会出的三种乱子**：
  - **脏读（Dirty Read）**：事务 A 改了数据但还没提交（随时可能回滚），事务 B 却读到了这个「没落袋」的临时数据。
  - **不可重复读（Non-repeatable Read）**：同一个事务 A 里，前后两次查同一行数据，结果不一样——因为中间事务 B 把这行数据**修改并提交**了。
  - **幻读（Phantom Read）**：同一个事务 A 里，按同一个条件（比如 `WHERE status = 0`）前后查两次，第二次莫名其妙**多出来（或少了）几行**，像出现幻觉一样——因为中间事务 B **新插入（或删除）并提交**了符合条件的行。
- **MVCC（Multi-Version Concurrency Control，多版本并发控制）**：MySQL InnoDB 用来实现「读不阻塞写、写不阻塞读」的机制。通俗说就是：**改一行数据时，不把旧数据直接抹掉，而是把旧版本留下来串成一条历史链；不同时间开启的事务，按自己的「拍照时间点」去挑该看哪个版本**。

**2. 四种隔离级别对比表（从低到高）**

| 隔离级别 | 脏读 | 不可重复读 | 幻读 | 常见说明 |
| --- | --- | --- | --- | --- |
| **读未提交（Read Uncommitted, RU）** | 可能 | 可能 | 可能 | 几乎不用，连没提交的都能读 |
| **读已提交（Read Committed, RC）** | 不会 | 可能 | 可能 | Oracle 默认；每次 `SELECT` 重新拍一张快照 |
| **可重复读（Repeatable Read, RR）** | 不会 | 不会 | 快照读不会；特殊混合场景仍可能 | **MySQL InnoDB 默认级别**；整个事务共用第一次 `SELECT` 拍的快照 |
| **串行化（Serializable）** | 不会 | 不会 | 不会 | 读也加锁，并发性能最差 |

**3. 一句话标准结论**
- **MVCC 怎么实现不加锁读一致快照**：靠三大件配合——每行记录的**隐藏列（`trx_id` 最近修改事务 ID、`roll_pointer` 回滚指针）**、存放历史版本的 **Undo Log（回滚日志）版本链**，以及查询时生成的 **ReadView（读视图/一致性快照）**。
- **RR 能不能完全解决幻读**：**不能 100% 解决，要分读的方式**。
  - 纯**快照读**（普通 `SELECT`）：靠第一次查询生成的 ReadView 复用，整个事务里看不到别人新插的行，**不会出现幻读**。
  - 纯**当前读**（`SELECT ... FOR UPDATE`、`UPDATE`、`DELETE`）：InnoDB 靠 **Next-Key Lock（临键锁 = 行锁 + 间隙锁）** 锁住范围，挡住别人往间隙里插入新行，也能防幻读。
  - **但「快照读 + 自己执行当前读/更新 + 再快照读」混合场景下，仍会出现幻读！**

---

### 二、延伸（步骤、原理、对比和边界）

**1. MVCC 三大件如何一步步配合工作**
假设 `account` 表里 `id = 1` 这行原本余额是 `100`，由事务 ID = 50 创建并提交。

1. **隐藏列与 Undo Log 版本链**：
   - InnoDB 每一行数据除了你的业务字段，后台还悄悄存了两个关键隐藏列：
     - `trx_id`：最后一次修改这行数据的事务 ID；
     - `roll_pointer`：一个指针，指向 `Undo Log` 里这行数据被修改前的旧版本。
   - 当事务 101 把余额从 `100` 改成 `200` 并提交后，行里最新数据是 `(余额=200, trx_id=101)`，它的 `roll_pointer` 指着 Undo Log 里的旧版本 `(余额=100, trx_id=50)`。多次修改就串成了一条从新到旧的**版本链**。

2. **ReadView（读视图）里记了什么**：
   当一个事务执行普通 `SELECT` 生成 ReadView 时，里面记录 4 个核心值：
   - `m_ids`：生成这一刻，系统里**所有还没提交的活跃事务 ID 列表**；
   - `min_trx_id`：`m_ids` 里最小的那个事务 ID；
   - `max_trx_id`：系统下一个将要分配的事务 ID（不是 `m_ids` 最大值，是全局下一个 ID）；
   - `creator_trx_id`：创建这个 ReadView 的当前事务自己的 ID。

3. **可见性判断规则（逐条比对版本链上的 `trx_id`）**：
   沿着版本链从最新版本往旧版本找，拿到一个版本的 `trx_id`：
   - 情况 1：`trx_id == creator_trx_id` → 是我自己改的，**可见**。
   - 情况 2：`trx_id < min_trx_id` → 说明这个版本在拍快照前就已经提交了，**可见**。
   - 情况 3：`trx_id >= max_trx_id` → 说明这个版本是拍快照之后才新开的事务改的，**不可见**，顺着 `roll_pointer` 找上一个旧版本。
   - 情况 4：`min_trx_id <= trx_id < max_trx_id` → 看 `trx_id` 在不在 `m_ids` 里：
     - **在 `m_ids` 里**：说明拍快照时它还没提交，**不可见**，继续找旧版本；
     - **不在 `m_ids` 里**：说明拍快照前它已经提交了，**可见**。

4. **RC（读已提交）和 RR（可重复读）底层唯一核心区别**：
   - **RC**：每次执行普通 `SELECT`，都会**重新生成一个新的 ReadView**，所以别的事务只要提交了，下一句 `SELECT` 就能立刻看到新值。
   - **RR**：只在事务里**第一次执行普通 `SELECT` 时生成一次 ReadView**，后面整个事务里的普通 `SELECT` 全都复用这一张 ReadView，所以看到的数据始终一致。

**2. 边界演示：RR 级别下「仍然发生幻读」的经典 SQL 顺序**
输入与执行顺序如下（两个并发事务 A 和 B，隔离级别为默认 RR）：

```sql
-- 初始状态：user 表里没有 id = 5 这行数据

-- 步骤 1（事务 A）：普通快照读，生成 ReadView
BEGIN;
SELECT * FROM user WHERE id = 5;
-- 输出：空（0 行）

-- 步骤 2（事务 B）：插入 id = 5 并提交
BEGIN;
INSERT INTO user(id, name) VALUES (5, 'Tom');
COMMIT;

-- 步骤 3（事务 A）：再次普通快照读，复用步骤 1 的 ReadView
SELECT * FROM user WHERE id = 5;
-- 输出：依然是空（MVCC 挡住了）

-- 步骤 4（事务 A）：执行当前读的 UPDATE（关键行！）
UPDATE user SET name = 'Jerry' WHERE id = 5;
-- 重点：UPDATE 是当前读，它能看到并修改事务 B 已提交的 id = 5 这行，
-- 并且把这行的 trx_id 改成了事务 A 自己的 ID！输出：Affected rows: 1

-- 步骤 5（事务 A）：再次普通快照读
SELECT * FROM user WHERE id = 5;
-- 输出：(id=5, name='Jerry')！
-- 刚才查还是 0 行，现在突然冒出 1 行（因为 trx_id == creator_trx_id 变成了可见）——幻读发生！
COMMIT;
```

- **为什么会发生**：步骤 4 的 `UPDATE` 属于**当前读**（必须读最新已提交数据，不能拿旧快照改），改完后把那行的 `trx_id` 改成了事务 A 自己；步骤 5 再按 ReadView 规则判断时命中了「情况 1：是我自己改的，可见」，于是这行「凭空出现」了。

---

### 三、业务问题教学示例（教学示例，非已核实事故，请勿当作个人项目经历）

**场景**：某财务对账后台在默认 RR 隔离级别下跑一个「先查有没有日结记录，没有就插入」的接口，但开发为了省事没有给 `biz_date` 加唯一索引，也没用 `FOR UPDATE`。

**按发生顺序看问题怎么出现**：
1. 两个并发请求（事务 A 和事务 B）几乎同时进来，都要为 `2026-12-21` 生成日结单。
2. 事务 A 先执行普通 `SELECT * FROM daily_settle WHERE biz_date = '2026-12-21'`，生成了 ReadView，查到 0 条，于是准备插入。
3. 与此同时，事务 B 也查到 0 条，抢先一步 `INSERT` 了 `2026-12-21` 的记录并 `COMMIT`。
4. 事务 A 接着执行 `UPDATE daily_settle SET status = 1 WHERE biz_date = '2026-12-21'`（或直接 `INSERT`）。因为之前是普通快照读，没加间隙锁，事务 B 顺利插进去了；如果事务 A 做 `UPDATE`，会意外改到事务 B 刚插的记录，再 `SELECT` 时就出现「明明刚查没有，怎么多出一条」的幻读；如果事务 A 直接 `INSERT`，还会插出两条重复的日结单。

**怎么处理**：
1. **防重最稳的底座是数据库唯一索引**：给 `biz_date` 建 `UNIQUE KEY`，哪怕两个事务同时插，数据库层面保证只有一个成功，另一个捕获 `DuplicateKeyException` 转成查询或幂等返回。
2. 如果确实要在事务里「先查范围再决定写」，且必须防止并发插入，应在一开始就用 `SELECT ... FOR UPDATE`（当前读 + 间隙锁/临键锁）把范围锁住，或者根据业务评估是否改用 **RC（读已提交）+ 乐观锁/唯一索引**（很多互联网公司会改用 RC，减少 RR 下间隙锁导致的死锁概率）。

---

### 四、两年经验怎么答更像实战

> 「MySQL InnoDB 默认是可重复读（RR）。它能做到高并发下读不阻塞写，靠的是 **MVCC**：每行数据带 `trx_id` 和 `roll_pointer` 隐藏列，把历史修改串在 Undo Log 版本链里；查询时生成 `ReadView` 记录当前活跃事务列表，按版本链判断哪一版可见。RC 和 RR 的本质区别就是 **RC 每次 SELECT 都重新拍 ReadView，RR 整个事务复用第一次 SELECT 的 ReadView**。至于 RR 能不能彻底解决幻读，我会分两句答：纯普通查询靠 MVCC 不会幻读，纯加锁查询靠 Next-Key Lock（行锁+间隙锁）也能防住，但如果一个事务里先快照读、中间夹了一条当前读的 `UPDATE` 把别人新插的行改成了自己的 `trx_id`，再快照读还是会出现幻读。实际业务里像防止重复建单，我们不会盲目指望 RR 兜底，而是直接上**唯一索引**或者开事务时明确用 `FOR UPDATE`。」

---

## 第 4 题：Vue3 里 `ref` 和 `reactive` 有什么区别？底层 `Proxy` 响应式是怎么触发页面更新的？为什么解构 `reactive` 对象会丢失响应式？

### 一、标准答（先是什么、为什么）

**1. 先用大白话讲清楚几个术语**
- **响应式（Reactivity）**：平时写原生 JavaScript，你把 `count = 1` 改成 `count = 2`，网页上的数字不会自己变，你得手动去改 DOM（网页元素）。Vue 的「响应式」就是：**你只管改数据变量，框架自动知道哪个组件用到了这个数据，并自动帮你把页面那一块重新渲染成新值**。
- **`Proxy`（代理对象）**：ES6（现代 JavaScript 标准）自带的能力。你可以给一个普通对象套上一层「门卫（Proxy）」：以后谁来**读属性（`get`）**、**改属性（`set`）**、**删属性（`deleteProperty`）**，都会先经过门卫拦截，门卫就能趁机记账和发通知。
- **依赖收集（Track）和派发更新（Trigger）**：
  - **依赖收集**：页面渲染时去读 `state.count`，门卫 `get` 拦住它，记在小本本上：「哦，订单卡片组件依赖了 `state.count`」。
  - **派发更新**：用户点按钮执行 `state.count++`，门卫 `set` 拦住它，翻开小本本通知刚才记下来的所有组件：「`state.count` 变了，你们赶紧重新渲染」。

**2. `ref` 和 `reactive` 的核心区别**
- **能包的数据类型不同**：
  - `ref`：基本类型（数字、字符串、布尔）和对象/数组**全都能包**。
  - `reactive`：**只能包对象类型**（普通对象、数组、Map、Set），不能直接包数字或字符串。
- **读写方式不同**：
  - `ref`：在 `<script>` 代码里必须通过 **`.value`** 读写（如 `count.value++`）；在 `<template>` 模板里 Vue 会自动帮你拆包，直接写 `{{ count }}`。
  - `reactive`：直接像普通对象一样点属性读写（`form.name = 'Mike'`），不用 `.value`。
- **整体替换时的表现不同**：
  - `ref`：`list.value = newList` 直接整体替换数组或对象，**依然保持响应式**（因为你改的是 `ref` 外壳的 `.value` 属性，能被拦截到）。
  - `reactive`：如果写 `let form = reactive({ name: '' }); form = { name: 'Mike' };`，直接把变量重新赋值，**响应式彻底断掉**（因为你只是把局部变量指到了一个新普通对象上，原 `Proxy` 根本不知道）。

**3. 一句话标准结论**
- **底层机制**：Vue3 靠 `Proxy` 拦截对象的 `get` 做**依赖收集（track）**、拦截 `set` 做**派发更新（trigger）**；`ref` 对基本类型用带 `get value() / set value()` 的包装对象（`RefImpl`）拦截，对对象类型内部会自动再套一层 `reactive`（`Proxy`）。
- **为什么解构 `reactive` 会丢失响应式**：因为 `Proxy` 的拦截能力是绑在**整个代理对象**上的，当你写 `const { count } = state` 时，相当于把基本类型值 `0` 拷贝出来赋给了一个普通局部变量 `count`，以后读/改 `count` 根本不再经过 `state` 这个 `Proxy` 门卫，自然不会触发依赖收集和更新。

---

### 二、延伸（步骤、原理、对比和边界）

**1. 看一段对比代码：输入、执行顺序、关键行与输出**

```vue
<script setup lang="ts">
import { ref, reactive, toRefs } from 'vue'

// 输入 1：ref 包装基本类型和列表
const total = ref(0)
const orderList = ref<string[]>([])

// 输入 2：reactive 包装表单对象
const form = reactive({ keyword: '手机', page: 1 })

// 错误示范（关键行 A）：直接解构 reactive，拿到的是普通字符串拷贝
const { keyword } = form

// 正确做法（关键行 B）：用 toRefs 把每个属性转成和原对象联动的 ref
const { page } = toRefs(form)

function handleSearch() {
  // 执行顺序 1：修改 ref 的 .value，触发 setter -> trigger -> 页面更新
  total.value += 1
  // 执行顺序 2：整体替换数组，改的仍是 .value，页面正常更新
  orderList.value = ['订单A', '订单B']

  // 执行顺序 3：直接改 form.keyword，经过 Proxy 的 set，但前面解构出的 keyword 变量仍是旧值 '手机'
  form.keyword = '电脑'
  console.log('解构出的普通变量 keyword =', keyword) // 输出：'手机'（没变！）

  // 执行顺序 4：改 toRefs 出来的 page.value，内部直接转发去改 form.page，两边同步且页面更新
  page.value = 2
  console.log('form.page =', form.page) // 输出：2
}
</script>
```

**2. Vue3 的 `Proxy` 相比 Vue2 的 `Object.defineProperty` 强在哪里？（高频对比）**
- **Vue2（`Object.defineProperty`）的痛点**：
  1. 只能劫持「**已经存在**的单个属性」，所以后来给对象**新增属性**或**删除属性**（`delete obj.a`）它根本检测不到，必须手写 `Vue.set` / `Vue.delete`；
  2. 无法直接监听数组通过下标修改（`arr[0] = 1`）和修改 `arr.length`，只能靠重写数组的 `push/pop/splice` 等 7 个方法打补丁；
  3. 初始化时要递归遍历整个深层对象，对象大时启动慢。
- **Vue3（`Proxy`）的改进**：
  1. 直接代理**整个对象**，天然支持新增属性、删除属性、数组下标赋值和 `length` 变化，不再需要 `Vue.set`；
  2. **懒代理（惰性响应式）**：只有当你真正 `get` 访问到深层嵌套属性 `state.a.b` 时，才动态把 `state.a` 转成 `Proxy`，初始化性能明显更好。

**3. 依赖收集的底层结构（加分点）**
Vue3 内部维护了一个三层映射表：
- **`WeakMap<target, Map>`**：Key 是原始对象（用 `WeakMap`，对象不用了就能被垃圾回收，防内存泄漏）；
- **`Map<key, Set>`**：Key 是这个对象的某个属性名（比如 `'count'`）；
- **`Set<ReactiveEffect>`**：存着所有依赖了这个属性的副作用函数（比如组件的渲染函数、`computed`、`watch`）。
- 读取时往 `Set` 里加函数（`track`），修改时取出 `Set` 里所有函数放进异步调度队列批量执行（`trigger`，同一轮多次修改合并成一次 DOM 更新，避免频繁重绘页面）。

**4. 开发中的选型建议（边界）**
- Vue3 官方目前更推荐**默认优先用 `ref`**：基本类型、接口返回的数组/对象都能统一用 `ref`，整体赋值 `data.value = res` 不会断响应式，而且写 `.value` 能一眼看出这是响应式变量。
- `reactive` 更适合结构固定、字段较多的本地表单对象（如 `searchForm`），但记住两条铁律：**不整体重新赋值**、**解构必用 `toRefs()`**。

---

### 三、业务问题教学示例（教学示例，非已核实事故，请勿当作个人项目经历）

**场景**：某后台管理系统有一个「订单列表页」，开发者用 `reactive` 写了筛选条件和列表数据，点击「重置」或拉取接口后，发现页面表格纹丝不动。

**按发生顺序看问题怎么出现**：
1. 开发者写了 `let tableData = reactive([])`，在 `fetchOrders()` 接口返回后写了 `tableData = res.data`（想把后端返回的数组整体赋进去）。
2. `tableData` 原本指向 `Proxy([])`，重新赋值后指向了普通数组 `res.data`，模板里绑定的还是旧 `Proxy([])`，导致页面永远显示空表格。
3. 另一个筛选子组件里，开发者从父组件拿了 `const { status, keyword } = props.filterForm`（直接解构了 `reactive` 对象），点击重置按钮修改了父组件的 `filterForm.status = ''`，子组件下拉框里的 `status` 因为是解构出来的普通字符串副本，界面完全没跟着清空。

**怎么处理**：
1. 列表数据改成 `const tableData = ref<Order[]>([])`，接口回来直接 `tableData.value = res.data`，干净利落且不断响应式（或者如果坚持用 `reactive`，只能用 `tableData.splice(0, tableData.length, ...res.data)` 原地改内容）。
2. 表单重置时用 `Object.assign(form, defaultForm())` 原地覆盖属性，而不是 `form = defaultForm()`。
3. 需要把对象属性解构出来给模板或组合函数（Composable）使用时，统一用 `toRefs(form)` 或 `toRef(form, 'status')`。

---

### 四、两年经验怎么答更像实战

> 「我在 Vue3 项目里一般默认用 `ref`，尤其是接口返回的列表和对象，因为 `list.value = res` 整体替换不会断响应式；`reactive` 主要拿来放字段固定、需要频繁改单个属性的表单对象。底层原理上，Vue3 用 `Proxy` 拦截对象的 `get` 做依赖收集（存进 `WeakMap -> Map -> Set` 三层结构），拦截 `set` 做异步批量更新；相比 Vue2 的 `Object.defineProperty`，它天然支持对象新增删除属性和数组下标修改，而且是懒代理。实际写业务最容易踩两个坑：一个是给 `reactive` 变量直接重新赋值，另一个是直接解构 `reactive` 导致拿到的是普通值拷贝、不再经过 `Proxy` 门卫从而丢失响应式，解决办法是列表优先用 `ref`、对象原地更新用 `Object.assign`、解构用 `toRefs`。」

---

### 今日动手练习建议

今天四道题正好串起「并发上下文 → 框架底层 → 数据库事务 → 前端响应式」，建议晚上花 30～40 分钟做两件小实验：
1. **后端小实验**：在你的 Spring Boot 练习项目里写一个 2 线程的 `ExecutorService`，在第一个任务里 `ThreadLocal.set("userA")` 但故意不调 `remove()`，看看第二个任务是不是直接读到了 `userA`；然后补上 `try ... finally { remove(); }` 验证修复效果。
2. **MySQL 小实验**：开两个终端窗口连本地 MySQL，照着第 3 题的 5 步 SQL 亲手跑一遍「快照读 → 另一窗口插入提交 → 当前窗口 `UPDATE` → 再次快照读」，亲眼看一次 RR 下混合当前读触发幻读的现象，面试讲起来会非常有底气。
