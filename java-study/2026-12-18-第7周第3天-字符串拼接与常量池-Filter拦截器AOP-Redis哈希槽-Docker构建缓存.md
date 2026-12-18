# 2026-12-18 第 7 周第 3 天：字符串拼接与常量池、Filter/拦截器/AOP、Redis 哈希槽、Docker 构建缓存

今天是 **12 月 18 日，第 7 周第 3 天**。四周冲刺结束后，现在处于综合错题与高频题轮换阶段：避开最近两天刚讲过的原题（12 月 16 日的阻塞队列、`WHERE` 与 `HAVING`、Vue3 模板引用与 `defineExpose`、自定义注解；12 月 17 日的线程状态与 `wait/sleep`、`DELETE/TRUNCATE/DROP`、Vue3 动态组件、Java 序列化），今天补上最近几轮没单独展开的四个高频方向——Java 与 JVM 基础、Spring MVC、Redis 集群、Docker 构建：

1. **Java 基础与 JVM**：`String`、`StringBuilder`、`StringBuffer` 有什么区别？字符串常量池在 JVM 里是怎么工作的？循环里用 `+` 拼字符串为什么慢？`new String("abc")` 到底创建了几个对象？
2. **Spring / Spring MVC**：`Filter`（过滤器）、`Interceptor`（拦截器）和 `AOP`（面向切面编程）有什么区别？一个 HTTP 请求进来时它们的执行顺序是什么？各自适合放什么逻辑？
3. **Redis 集群**：Redis Cluster（集群模式）里的 16384 个哈希槽（Hash Slot）是怎么工作的？`MOVED` 和 `ASK` 重定向有什么区别？为什么集群里执行 `MGET` 或 Lua 脚本会报 `CROSSSLOT` 错误，Hash Tag `{}` 怎么解决？
4. **Docker**：Dockerfile 的构建缓存（Build Cache）是怎么命中和失效的？为什么改了一行 Java 代码，重新打包却把 Maven 依赖全重新下载了一遍？`.dockerignore` 和 `COPY` / `ADD` 分别有什么坑？

以下业务案例全部为**教学示例**，用来帮助理解原理和排查思路，不是已核实的线上事故，也不要直接当作自己的个人项目经历。

---

### 1. Java 基础与 JVM：`String`、`StringBuilder`、`StringBuffer` 有什么区别？字符串常量池怎么工作？循环里用 `+` 拼字符串为什么慢？`new String("abc")` 创建了几个对象？

#### 这是什么（零基础先看懂内存词汇）

先把几个 JVM（Java Virtual Machine，Java 虚拟机，也就是负责把 Java 程序跑起来的“运行环境”）里的基础词用大白话讲清楚：

- **堆（Heap）**：JVM 里最大的一块公共内存，用来存放我们用 `new` 出来的对象（比如一个订单对象、一个字符串对象）。所有线程都可以访问堆里的对象。
- **栈（Stack）**：每条线程自己独享的一小块内存，用来记录“现在执行到哪个方法了”以及方法里的局部变量（比如 `String s = ...` 中的变量名 `s` 本身存在栈里，里面存的是一个指向堆里真实对象的地址）。
- **垃圾回收（GC，Garbage Collection）**：堆的空间有限。当堆里某个对象再也没有任何变量指向它时，它就变成了“垃圾”。JVM 会定期启动垃圾回收器，把这些没人要的对象清理掉，腾出空间。垃圾越多，GC 越频繁，程序就越容易卡顿。
- **字符串常量池（String Pool）**：堆里划出来的一张“去重登记表”（底层类似哈希表，从 JDK 7 开始放在堆里）。程序里直接用双引号写出来的字符串字面量（比如 `"abc"`），JVM 会先去这张表里查：如果已经有 `"abc"` 了，就直接复用同一个对象，不再重复 `new`，从而省内存。
- **字节码（Bytecode）**：我们写的 `.java` 源代码，经编译器（`javac`）编译后生成的 `.class` 中间指令，JVM 实际执行的是字节码。

再看今天的主角：

- **`String`**：不可变字符串。一旦创建，里面的字符内容不能改。你每次对它做拼接或替换，其实都是新造一个 `String` 对象。
- **`StringBuilder`**：可变字符串。内部维护一个可以自动扩容的字符/字节数组（JDK 8 是 `char[]`，JDK 9 起改成了 `byte[]` 加编码标记 `coder`，省英文内存）。往后面追加内容时直接在原数组里写，不反复造新对象。它**不加锁**，单线程最快，但多线程同时改它可能写乱。
- **`StringBuffer`**：也是可变字符串，用法和 `StringBuilder` 几乎一模一样，区别在于它的关键方法（如 `append`）上加了 `synchronized`（同步锁，同一时刻只允许一个线程进去改），所以**线程安全**，但多了加锁解锁的开销，单线程比 `StringBuilder` 慢。

#### 为什么需要区分它们

业务代码里到处都在拼字符串：拼日志、拼 SQL、拼导出 CSV 的每一行、拼缓存 Key。如果只在两个词之间拼一次，用谁差别不大；但如果在循环里拼几万次，选错类型会导致堆里瞬间产生几万个短命对象，疯狂触发垃圾回收，CPU 飙高、接口超时。

#### 简明标准答

| 对比维度 | `String` | `StringBuilder` | `StringBuffer` |
| --- | --- | --- | --- |
| 是否可变 | 不可变（修改即新建对象） | 可变（原地追加，不够时扩容） | 可变（原地追加，不够时扩容） |
| 线程安全 | 天生线程安全（因为不可变） | 不安全（无锁） | 线程安全（方法加了 `synchronized`） |
| 单线程性能 | 频繁拼接最慢 | 最快 | 居中（有锁开销） |
| 适用场景 | 少量拼接、作为 Map 的 Key、常量 | 方法内部的循环拼接（最常用） | 多线程共享同一个可变字符串缓冲（实际很少见） |

#### 延伸：原理、步骤、对比与边界

**1. 为什么循环里用 `+` 拼 `String` 会很慢？**

先看下面这段代码：

```java
// 输入：一个包含 10000 个商品编号的数组 ids
String result = "";
for (int i = 0; i < ids.length; i++) {
    result = result + ids[i] + ",";
}
// 输出：用逗号拼接后的长字符串
```

- **执行顺序与关键行**：
  - 在 JDK 8 中，编译器会把循环体里那一行 `result = result + ids[i] + ","` 编译成字节码：**每循环一次，就 `new` 一个新的 `StringBuilder`**，把旧 `result` 的全部内容拷进去，再追加 `ids[i]` 和 `","`，最后调用 `.toString()` 生成一个新的 `String` 对象赋给 `result`。
  - 也就是说，第 1 次拷贝 1 段，第 2 次拷贝 2 段……第 10000 次拷贝 10000 段。总拷贝字符数是 `1 + 2 + ... + n`，时间复杂度是 **O(n²)**，而且额外制造了上万个 `StringBuilder` 和中间 `String` 垃圾对象。
  - 在 JDK 9 及之后，单行 `+` 拼接改用 `invokedynamic` 调用 `StringConcatFactory`，能减少部分临时对象，但**放在循环里时，每次迭代依然要生成一个新的 `String` 并重新拷贝前面所有字符**，本质上仍然是 O(n²) 的拷贝开销。
- **正确写法**：在循环外面创建一个 `StringBuilder`，如果大概知道最终长度，提前传初始容量（如 `new StringBuilder(1024)`），减少数组扩容拷贝次数：

```java
StringBuilder sb = new StringBuilder(ids.length * 8);
for (int i = 0; i < ids.length; i++) {
    sb.append(ids[i]).append(',');
}
String result = sb.toString();
```

**2. 编译期常量折叠的边界（面试爱考）**

```java
String a = "ab";
String b = "a" + "b"; // 编译器直接合并成 "ab"，指向常量池同一个对象
String c = "a";
String d = c + "b";   // c 是普通变量，运行期才知道值，会在堆里新造对象
System.out.println(a == b); // 输出：true（比较的是对象地址）
System.out.println(a == d); // 输出：false（d 是堆里新对象，地址不同）
```

- 关键边界：`==` 比较的是两个变量指向的**内存地址是否相同**；比较字符串内容是否相等永远要用 `.equals()`。如果 `c` 加上 `final` 修饰且赋值为字面量（`final String c = "a"`），编译器能确定它不会变，也会做常量折叠，此时 `a == d` 才可能为 `true`。

**3. `new String("abc")` 到底创建了几个对象？**

答案是 **1 个或 2 个**，取决于执行前字符串常量池里有没有 `"abc"`：
- **情况一（常量池里还没有 `"abc"`）**：创建 **2 个对象**。第 1 个是字面量 `"abc"` 在字符串常量池里创建的对象；第 2 个是 `new String(...)` 在堆的普通区域新创建的一个 `String` 对象（它内部共享或引用相同的字符数据，但对象壳子是新的）。
- **情况二（常量池里之前已经有 `"abc"` 了）**：创建 **1 个对象**。常量池直接复用已有的 `"abc"`，只在堆的普通区域新建 1 个 `String` 对象。

**4. `intern()` 是干什么的？**

调用 `s.intern()` 时，JVM 会去字符串常量池查有没有和 `s` 内容一样的字符串：
- 如果池里有，直接返回池里那个对象的引用；
- 如果池里没有（JDK 7 及以后，因为常量池在堆里），不会再把字符内容复制一份，而是直接把堆里 `s` 的引用登记进常量池并返回它。
- **边界提醒**：不要乱用 `intern()`！如果把随机的订单号、UUID 这种几乎不重复的字符串全 `intern()` 进常量池，常量池哈希表会越来越大，查找冲突变多、内存占满，反而拖慢系统。

#### 业务问题教学示例（教学示例，非已核实事故）

- **场景**：一个后台报表导出接口，需要把 5 万条订单数据拼成 CSV 文本（每条约 200 字节，最终约 10 MB）返回给前端下载。
- **发生过程**：
  1. 开发者图省事，在 `for` 循环里写了 `csv = csv + order.toCsvLine() + "\n"`。
  2. 测试环境只有 200 条数据，不到 5 毫秒就返回了，完全没暴露问题。
  3. 上线后运营同学导出一整个月 5 万条订单：循环到第 2 万条时，每次拼接都要把前面几 MB 的字符串完整复制一遍，堆内存几秒内被几 GB 的短命字符串对象冲满。
  4. JVM 频繁触发垃圾回收（先是年轻代回收，很快大字符串直接进入老年代触发停顿更长的全局回收），CPU 飙到 95% 以上，同时来的其他查询接口也被拖慢甚至超时。
- **怎么处理**：
  1. 立刻改成在循环外使用 `StringBuilder`，或更进一步——**不要把 10 MB 完整拼成一个大字符串放进内存**，而是直接用 `BufferedWriter` 边遍历边流式写入 HTTP 响应输出流（或临时文件），内存占用从几百 MB 降到几十 KB。
  2. 加上导出条数上限或改成异步导出任务，避免单次大导出拖垮 Web 线程池。

#### 两年经验怎么答更像实战

别只背“`String` 不可变、`StringBuilder` 线程不安全、`StringBuffer` 加锁”。可以顺手补三句工程落地点：
1. “平时在方法里拼字符串优先用 `StringBuilder`，大概知道长度时我会顺手传个初始容量，减少底层数组扩容拷贝。”
2. “如果是导出大文件、拼几十 MB 的文本，连 `StringBuilder` 都不要攒在内存里，直接用流（`Writer` / `OutputStream`）边写边刷，避免大数组在堆里引发频繁 GC 或内存溢出。”
3. “`StringBuffer` 实际业务几乎用不到，真要多线程汇总结果，一般各线程自己拼完再合并，或者用并发集合，不会让多线程抢同一个 `StringBuffer` 的锁。”

---

### 2. Spring / Spring MVC：`Filter`（过滤器）、`Interceptor`（拦截器）和 `AOP`（切面）有什么区别？执行顺序是什么？各自适合做什么？

#### 这是什么

当用户在浏览器或 App 里发起一个 HTTP 请求，走到你的 Spring Boot 接口方法（Controller）之前，请求要经过好几道“安检门”。这三者就是不同位置的三道门：

- **`Filter`（过滤器）**：属于 **Servlet 规范**（Tomcat 这类 Web 容器自带的标准，不依赖 Spring）。它站在最外层，请求刚进 Tomcat、还没交给 Spring MVC 的总调度器（`DispatcherServlet`）之前，就先经过它；响应发回客户端之前，最后也经过它。
- **`Interceptor`（拦截器）**：属于 **Spring MVC 框架**。请求先进入 `DispatcherServlet`，找到对应的 Controller 方法前后，由拦截器拦住。因为它在 Spring 容器内部，所以可以很方便地注入 Spring 管理的 Bean（比如 `RedisTemplate`、`UserService`），也能拿到即将执行的 Controller 方法信息（`HandlerMethod`）。
- **`AOP`（Aspect-Oriented Programming，面向切面编程）**：属于 **Spring 核心框架**。它不局限于 HTTP 请求，而是通过动态代理（在目标对象外面包一层代理壳子）拦截**任何 Spring Bean 的方法调用**——不管是 Controller、Service 还是定时任务，只要被 Spring 管理，都能在方法执行前、执行后、抛异常时织入通用逻辑。

#### 为什么需要三套看似都能“拦截”的机制

因为不同需求需要看到的“上下文信息”不一样：
- 想改原始 HTTP 请求头、统一设置字符编码、拦住静态资源或不存在的路径——要在最外层做，用 `Filter`；
- 想校验登录态、检查某个接口上有没有标 `@RequireAdmin` 注解、记录接口级耗时——需要知道“这个请求对应哪个 Controller 方法”，用 `Interceptor`；
- 想给 Service 方法加声明式事务（`@Transactional`）、记录某个业务方法的入参出参和审计日志、统计某个方法耗时——需要精确拿到**方法的具体参数值、返回值和异常**，甚至不一定来自 HTTP 请求，用 `AOP`。

#### 简明标准答

| 对比维度 | `Filter`（过滤器） | `Interceptor`（拦截器） | `AOP`（切面） |
| --- | --- | --- | --- |
| 所属规范/框架 | Servlet 规范（依赖 Tomcat 等容器） | Spring MVC | Spring Core（不依赖 Web 容器） |
| 底层机制 | 函数回调（`FilterChain.doFilter`） | 反射 / Spring MVC 流程编排 | 动态代理（JDK 动态代理 / CGLIB） |
| 拦截范围 | 几乎所有进入容器的请求（含静态资源、404 等） | 只拦截进入 `DispatcherServlet` 的请求 | 任何 Spring Bean 的方法（不限于 Web） |
| 能否直接拿到方法参数值 | 不能（只能读原始 HTTP 流） | 不能直接拿到绑定后的 Java 参数对象（能拿到 `HandlerMethod` 注解/元信息） | **能**（`ProceedingJoinPoint.getArgs()` 直接拿到入参和返回值） |
| 能否注入 Spring Bean | Spring Boot 注册为 Bean 后可以 | 可以 | 可以 |

**一个正常 HTTP 请求的完整执行顺序（由外到内，再由内到外，像剥洋葱）**：

1. `Filter.doFilter()`（前半段）
2. `DispatcherServlet` 分发请求
3. `Interceptor.preHandle()`（返回 `true` 才放行）
4. 参数解析（把 JSON / 表单转成 Controller 方法的 Java 入参）
5. `AOP @Around` 前置 / `@Before`
6. **执行 Controller 目标方法**
7. `AOP @AfterReturning`（或异常时 `@AfterThrowing`） / `@After` / `@Around` 后半段
8. `Interceptor.postHandle()`（**注意：如果前面抛了未捕获异常，这一步不会执行**）
9. 视图渲染或写入响应体（以及 `@ControllerAdvice` 全局异常处理）
10. `Interceptor.afterCompletion()`（只要 `preHandle` 返回 `true`，哪怕中间抛异常，这一步也一定会执行，适合做资源清理如 `ThreadLocal.remove()`）
11. `Filter.doFilter()`（后半段）

#### 延伸：关键代码结构与常见边界坑

下面看一段简化示意代码，展示三者怎么配合，以及最容易踩的坑：

```java
// 1. Filter：放行必须调用 chain.doFilter，否则请求卡死在半路
public void doFilter(ServletRequest req, ServletResponse res, FilterChain chain)
        throws IOException, ServletException {
    String traceId = UUID.randomUUID().toString();
    MDC.put("traceId", traceId); // 写入日志上下文，让整条链路的日志都带 traceId
    try {
        chain.doFilter(req, res); // 关键行：把请求交给下一个 Filter 或 DispatcherServlet
    } finally {
        MDC.clear(); // 关键行：Tomcat 线程会复用，必须在 finally 里清理，防串日志
    }
}

// 2. Interceptor：preHandle 返回 false 直接截断，不再进 Controller
public boolean preHandle(HttpServletRequest req, HttpServletResponse res, Object handler) {
    // 校验 Token，合法则把 userId 放入 ThreadLocal，返回 true
    // 不合法则直接写 401 JSON 响应，返回 false
    return true;
}
public void afterCompletion(HttpServletRequest req, HttpServletResponse res, Object handler, Exception ex) {
    UserContext.clear(); // 关键行：同样在收尾清理 ThreadLocal
}
```

**三个高频面试边界点**：

1. **在 `Filter` 里读了请求体（`request.getInputStream()`），后面 Controller 的 `@RequestBody` 报空或流已关闭**：
   - 原因：HTTP 请求体的输入流（`InputStream`）默认只能读一次，读完指针就到末尾了。
   - 解法：在 `Filter` 里用 Spring 提供的 `ContentCachingRequestWrapper` 或自定义可重复读的 `HttpServletRequestWrapper` 把请求体缓存成字节数组，再把包装后的 `request` 传给 `chain.doFilter`。
2. **`Filter` 里抛异常，为什么 `@RestControllerAdvice` 全局异常处理器抓不到？**
   - 原因：`@RestControllerAdvice` 工作在 `DispatcherServlet` 内部，而 `Filter` 在 `DispatcherServlet` 外面！请求还没进 Spring MVC，或者已经退出了 Spring MVC，它自然管不到。
   - 解法：在 `Filter` 里自己 `try-catch` 直接写 JSON 响应，或者把异常转发给 `HandlerExceptionResolver` 处理。
3. **`AOP` 同类内部方法自调用（`this.methodB()`）不生效**：
   - 原因：`AOP` 靠外面的代理对象拦截；类内部直接调 `this.methodB()` 绕过了代理对象，所以切面逻辑（包括 `@Transactional`、自定义日志切面）不会触发。

#### 业务问题教学示例（教学示例，非已核实事故）

- **场景**：一个管理后台项目，开发想记录所有接口的请求参数（JSON 请求体）并做签名校验，把校验和读 `InputStream` 的逻辑写进了一个自定义 `Filter`，且校验失败时直接 `throw new BizException("签名错误")`，指望已有的 `@RestControllerAdvice` 统一返回友好 JSON。
- **发生过程**：
  1. 前端调用 `POST /api/order/create`，传入合法 JSON。
  2. 请求先进入自定义 `Filter`：代码读取了 `request.getInputStream()` 验签，验签通过后放行。
  3. 请求到达 Controller 的 `@RequestBody OrderCreateDTO dto` 时，Spring MVC 再去读 `InputStream`，发现流已经被读空，直接报错 `Required request body is missing`（请求体缺失）。
  4. 换一个错误签名的请求测试时，`Filter` 抛出 `BizException`，结果前端收到的不是统一的 `{code: 4001, msg: "签名错误"}`，而是 Tomcat 默认的 500 错误页，因为异常根本没进 `@RestControllerAdvice`。
- **怎么处理**：
  1. 签名校验保留在 `Filter`（因为要验原始字节流），但在 `Filter` 最前面用自定义 `CachedBodyHttpServletRequest` 把请求体缓存下来，保证下游 `@RequestBody` 可以重复读；同时限制最大缓存体大小（比如 1 MB），避免大文件上传把内存撑爆。
  2. `Filter` 验签失败时，不直接抛业务异常，而是直接设置 `response.setStatus(401)` 并输出统一格式的 JSON，或注入 `HandlerExceptionResolver` 交给统一异常处理。
  3. 纯业务审计日志（需要记录具体是哪位管理员改了哪个订单 ID）放到 `AOP` 切面里做，直接从 `JoinPoint` 拿解析好的 Java 对象参数。

#### 两年经验怎么答更像实战

可以按“分层职责”直接给面试官一个清晰的落地方案：
- “我平时会按请求层次来分工：**最外层 `Filter`** 放跟业务无关、所有请求都要走的横切动作，比如生成 `traceId` 放进日志 MDC、跨域、请求体包装、防 XSS；**`Interceptor`** 放跟接口鉴权和登录态相关的逻辑，比如解析 JWT 把用户信息放进 `ThreadLocal`、结合自定义注解校验角色，并在 `afterCompletion` 里清理 `ThreadLocal`；**`AOP`** 放需要拿到具体方法入参和返回值的逻辑，比如操作审计日志、接口防重提交、慢方法监控。另外我会特别注意 `Filter` 异常进不了 `@ControllerAdvice` 和输入流只能读一次这两个坑。”

---

### 3. Redis 集群：16384 个哈希槽怎么工作？`MOVED` 和 `ASK` 重定向有什么区别？为什么报 `CROSSSLOT`，Hash Tag `{}` 怎么解决？

#### 这是什么

当数据量大到一台 Redis 装不下（比如内存超过几十 GB），或者写并发高到一台 Redis 扛不住时，就需要把数据**拆成多份**，分散存到多台 Redis 主节点（Master）上，这就是 **Redis Cluster（Redis 集群模式）**。

但数据拆开后立刻面临一个问题：**客户端来读写一个 Key（比如 `user:1001`），怎么知道它应该存在 3 台主节点里的哪一台？**

- **哈希槽（Hash Slot）**：Redis Cluster 没有把 Key 直接对节点数量取模（因为加减一台机器会导致几乎所有 Key 的取模结果全变，引发大规模数据搬家）。相反，它引入了一个固定的中间层：**一共 16384 个编号从 0 到 16383 的虚拟槽位**。
  - 每个 Key 通过公式 `CRC16(key) % 16384` 算出一个固定的槽号（比如算出 5474）。
  - 集群把这 16384 个槽分给各个主节点负责（比如节点 A 管 0~5460，节点 B 管 5461~10922，节点 C 管 10923~16383）。
  - 以后加节点或缩节点时，只需要把**一部分槽位**从老节点搬到新节点，没动到的槽位完全不受影响。

#### 为什么需要 16384 个槽（而不是 65536 个）？

这是面试高频追问，核心是**心跳包大小**和**集群规模**的权衡：
- Redis 集群节点之间每秒会通过 Gossip 协议互发心跳包（汇报“我管哪些槽、我还活着”）。
- 心跳包里用一个位图（Bitmap，1 个槽占 1 个 bit）表示“本节点负责哪些槽”。
  - 16384 个槽 = `16384 / 8 = 2048` 字节 = **2 KB**，非常轻量；
  - 如果用 65536 个槽（`CRC16` 的最大范围），位图就是 **8 KB**，每个心跳包都背着 8 KB 会白白浪费大量内网带宽。
- 另外，Redis 官方建议集群主节点数量一般不超过 1000 个，16384 个槽分给几百个节点已经足够均匀，没必要再多。

#### 简明标准答

1. **定位流程**：客户端（如 Lettuce、Jedis）启动时会从集群拉取一份“槽位 → 节点地址”的映射表缓存在本地。每次执行命令，客户端先算 `CRC16(key) % 16384`，查本地表直接发给对应主节点。
2. **`MOVED` 重定向**：如果槽位归属已经**永久改变**（比如扩容完成了，但客户端本地映射表还是旧的），老节点会回复 `-MOVED <slot> <new_ip:port>`。客户端收到后，不仅要把这次请求重发给新节点，还会**更新本地的槽位映射表**，以后直接找新节点。
3. **`ASK` 重定向**：如果某个槽正在**迁移进行中**（一部分 Key 已经搬到了新节点，另一部分还在老节点），客户端先找老节点：如果老节点里还有这个 Key 就直接返回；如果已经搬走了，老节点会回复 `-ASK <slot> <new_ip:port>`。客户端收到后，先给新节点发一条 `ASKING` 命令再发原命令，**但不会更新本地映射表**（因为迁移还没结束，下个同槽的 Key 可能还在老节点）。
4. **`CROSSSLOT` 错误与 Hash Tag `{}`**：像 `MGET k1 k2`、`MSET`、`SUNION` 或操作多个 Key 的 Lua 脚本，要求涉及的所有 Key 都在**同一个槽位**（进而确保在同一台节点上原子执行）。如果算出来的槽号不同，Redis 会直接报错：`CROSSSLOT Keys in request don't hash to the same slot`。
   - **解法**：利用 **Hash Tag（哈希标签）**——如果 Key 里包含 `{...}`，Redis 只会对**第一个 `{` 和其后第一个 `}` 之间的非空子串**计算 CRC16！比如 `order:{1001}:info` 和 `order:{1001}:items`，大括号里都是 `1001`，算出的槽号一模一样，就能保证落在同一个节点上。

#### 延伸：`MOVED` 与 `ASK` 对比表及 Hash Tag 边界

| 对比维度 | `MOVED` 重定向 | `ASK` 重定向 |
| --- | --- | --- |
| 发生时机 | 槽位归属已经确定改变，客户端路由表过时 | 槽位正在从源节点向目标节点迁移中 |
| 是否更新客户端本地路由表 | **是**（后续请求直接去新节点） | **否**（仅本次临时去新节点） |
| 访问目标节点前是否需发 `ASKING` | 不需要 | **需要**（目标节点在导入状态，不带 `ASKING` 会被拒） |

**使用 Hash Tag `{}` 的两个重要边界**：

1. **只认第一对非空大括号**：
   - `{user1001}:profile` → 对 `user1001` 做哈希；
   - `user:{}:info` → 大括号里是空的，规则不生效，对整个 Key 做哈希；
   - `a:{b}:{c}` → 只看第一对非空括号，对 `b` 做哈希。
2. **千万不要用粒度太粗的 Hash Tag，否则会造成数据倾斜（热分片）**：
   - 反例：把所有订单 Key 都写成 `{order}:10001`、`{order}:10002`……结果所有订单全算成同一个槽号，全部挤到集群里的某一台机器上！这台机器内存爆满、CPU 打满，其他机器闲着，集群直接退化成单机。
   - 正例：大括号里应该放**离散度高、仅在业务上必须一起操作的维度**，比如用户 ID `{u:9527}` 或单个订单 ID `{ord:8848}`。

#### 业务问题教学示例（教学示例，非已核实事故）

- **场景**：一个电商系统原本在测试环境和上线初期用的是单机 Redis，商品详情页用 `MGET product:101 product:102 stock:101 stock:102` 一次批量查多个商品信息和库存，还有一个扣减库存的 Lua 脚本同时操作 `stock:101` 和 `sold:101` 两个 Key。
- **发生过程**：
  1. 业务量上来后，运维把 Redis 升级成了 3 主 3 从的 Redis Cluster。
  2. 刚切流量，商品详情页和下单接口大面积报错：`CROSSSLOT Keys in request don't hash to the same slot`。
  3. 排查发现：单机 Redis 所有 Key 都在一台机器上，`MGET` 和多 Key Lua 脚本随便用；换成集群后，`stock:101` 和 `sold:101` 算出的槽号不同，落在不同主节点上，Redis 拒绝跨节点执行。
- **怎么处理**：
  1. 对于**必须原子执行的 Lua 脚本**（同一个商品的 `stock` 和 `sold`）：把 Key 规范改成 `stock:{101}` 和 `sold:{101}`，用商品 ID 作为 Hash Tag，保证同一商品的相关 Key 永远在同一个槽、同一台节点上。
  2. 对于**批量查询不同商品**（`product:101`、`product:102` 本来就不该塞进同一个槽）：拆掉单条 `MGET`，改为在客户端先按槽号/节点分组，对每个节点分别用 Pipeline（管道）或分组 `MGET` 并发查，最后在 Java 代码里汇总结果（注意：Spring Data Redis / Lettuce 某些封装会自动拆分，但原生 `MGET` 和 Lua 不会，上线前必须在集群环境实测）。

#### 两年经验怎么答更像实战

可以这样组织：“我会先讲清楚 16384 个槽位的映射机制，以及为什么是 16384 而不是 65536（心跳包位图大小 2 KB vs 8 KB 的权衡）。然后重点讲开发中最容易踩的迁移坑——**从单机/哨兵切到 Cluster 时，跨槽批量命令（`MGET`、事务、多 Key Lua）会报 `CROSSSLOT`**。解决上要分场景：强绑定要原子操作的 Key 用细粒度 Hash Tag（比如 `{orderId}`）绑到同一槽，同时绝对避免用 `{order}` 这种粗粒度标签导致数据倾斜；不要求原子的跨商品批量读，就按节点分组并发查。”

---

### 4. Docker：Dockerfile 构建缓存怎么命中和失效？为什么改一行代码会把 Maven 依赖重下？`.dockerignore` 和 `COPY`/`ADD` 有什么坑？

#### 这是什么

- **镜像层（Image Layer）**：Docker 镜像不是一整块铁板，而是像千层蛋糕一样一层层叠起来的。Dockerfile 里的每一条指令（比如 `FROM`、`COPY`、`RUN`）都会产生一个新的只读层。
- **构建缓存（Build Cache）**：当你执行 `docker build` 时，Docker 会从上到下逐行检查每条指令：“上一层的基础一样吗？这条指令的写法和要拷贝的文件内容，跟上次构建时一模一样吗？”如果完全一样，Docker 就**直接复用上次留下的现成镜像层**（日志里显示 `CACHED`），跳过执行，瞬间完成；只要某一行变了，**这一行以及它下面的所有行，缓存全部失效**，必须重新执行。
- **构建上下文（Build Context）**：执行 `docker build .` 时，最后那个点 `.` 表示“把当前目录打包发给 Docker 守护进程（Daemon）作为构建材料”。
- **`.dockerignore`**：用法和 `.gitignore` 一样，告诉 Docker：“打包构建上下文时，把这些不需要的文件（如 `.git`、`node_modules`、本地 `target/`、日志文件、密钥文件）排除掉，别发过去。”

#### 为什么需要理解构建缓存

写得不好的 Dockerfile，改一行 `System.out.println` 都要重新执行 `mvn package` 下载几百 MB 依赖，一次构建 5 分钟，CI/CD（持续集成/部署流水线）天天排队；写得好的 Dockerfile，依赖层稳稳命中缓存，改代码后重新打包只要几秒钟。

#### 简明标准答

1. **缓存命中与失效规则**：
   - 自顶向下逐层比对。
   - 对于 `RUN` 等命令指令：检查“父层是否一致 + 指令字符串本身是否一致”（注意：Docker 不会去联网检查 `apt-get update` 或 `mvn` 远端有没有新包）。
   - 对于 `COPY` / `ADD` 指令：除了指令本身，还会计算**被拷贝文件的校验和（内容、权限等）**。哪怕只改了一个字节，这一层的缓存就失效，**其后所有层的缓存也跟着级联失效**。
2. **为什么改一行 Java 代码会重下 Maven 依赖**：
   - 因为把 `COPY . .` 写在了 `RUN mvn dependency:go-offline` 或 `RUN mvn package` 的前面！改一行源码 → `COPY . .` 层校验和变化 → 缓存失效 → 下面的 `RUN mvn ...` 只能从零重新下载依赖。
   - **正确做法（变化频率低的放上面，变化频率高的放下面）**：先只 `COPY pom.xml .` → 执行 `RUN mvn dependency:go-offline` 下载依赖（这层会被缓存）→ 再 `COPY src ./src` → 执行 `RUN mvn package -DskipTests`。只要 `pom.xml` 没改，依赖层永远命中缓存。
3. **`COPY` 与 `ADD` 的区别**：
   - `COPY`：老老实实把本地文件/目录拷贝进镜像，行为透明可预测，**官方推荐默认用 `COPY`**。
   - `ADD`：除了 `COPY` 的功能，还多了两个“隐式魔法”——(1) 如果源是本地压缩包（如 `.tar.gz`），会自动解压到目标目录；(2) 如果源是远程 URL，会自动下载（但不自动解压，且文件权限默认 600，也不会自动清理缓存）。因为隐式行为容易埋坑，除非明确需要自动解压本地 tar 包，否则一律用 `COPY`（下载远端文件推荐在 `RUN` 里用 `curl` 校验并清理）。

#### 延伸：反例 vs 正例 Dockerfile 逐行对比

**反例（每次改代码都全量重下依赖）**：

```dockerfile
FROM maven:3.9-eclipse-temurin-17 AS builder
WORKDIR /app
COPY . .                    # 坑1：源码、.git、本地日志全拷进去了，改一行代码这里就失效
RUN mvn clean package -DskipTests  # 坑2：上一层失效，这里被迫重新下载全部依赖
```

**正例（利用层缓存 + 多阶段构建）**：

```dockerfile
# 第一阶段：编译打包
FROM maven:3.9-eclipse-temurin-17 AS builder
WORKDIR /app

# 关键行1：先只拷贝依赖清单。只要 pom.xml 不变，下面两层一直命中缓存
COPY pom.xml .
RUN mvn dependency:go-offline -B

# 关键行2：再拷贝经常变动的源码并编译（依赖已在本地仓库，无需联网）
COPY src ./src
RUN mvn package -DskipTests -B

# 第二阶段：只拿成品 JAR 放进轻量运行镜像（镜像体积从 ~700MB 降到 ~200MB）
FROM eclipse-temurin:17-jre-alpine
WORKDIR /app
COPY --from=builder /app/target/*.jar app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
```

**配套的 `.dockerignore`（同样关键）**：

```text
.git
target
node_modules
*.log
.env
.idea
```

**两个高频边界点**：

1. **`apt-get update` 和 `apt-get install` 拆成两行 `RUN` 的坑**：
   - 如果把 `RUN apt-get update` 单独写一行，它会被缓存很久；几个月后你改了下一行的 `RUN apt-get install -y curl`，Docker 复用旧的索引层去装新包，经常因为远端旧版本包已下架而报错 404。
   - 正确写法：合并成一条 `RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*`，既防旧索引又清缓存减体积。
2. **BuildKit 的缓存挂载（加分项）**：
   - 现代 Docker 默认开启 BuildKit，在多模块 Maven 项目里可以用 `RUN --mount=type=cache,target=/root/.m2 mvn package -DskipTests`，即使 `pom.xml` 改了一行新加一个依赖，之前下载过的老依赖依然留在缓存挂载目录里，不用全部重下。

#### 业务问题教学示例（教学示例，非已核实事故）

- **场景**：一个前后端同仓（或带大体积测试数据）的 Spring Boot 项目，项目根目录没有写 `.dockerignore`，且 Dockerfile 第一行就是 `COPY . .`。
- **发生过程**：
  1. 开发者在本地调试后，目录里留了 800 MB 的 `target/`、`.git/` 历史和几百 MB 的 `logs/` 文件，还有一份本地测试用的 `.env`（里面有数据库密码）。
  2. 执行 `docker build -t order-app:1.0 .`，光“Sending build context to Docker daemon”这一步就卡了 40 秒；接着因为每次构建本地日志都在变，`COPY . .` 永远无法命中缓存，每次都重新拉 Maven 依赖，单次构建耗时长达 6 分钟。
  3. 更危险的是，`COPY . .` 把 `.env` 也打进了构建阶段镜像层里，如果后面没做多阶段构建直接推仓库，敏感配置就跟着镜像泄露了。
- **怎么处理**：
  1. 立刻补上 `.dockerignore`，把 `.git`、`target`、`logs`、`.env`、`node_modules` 等全部排除，构建上下文从 1 GB 缩到几 MB。
  2. 重写 Dockerfile：拆分 `COPY pom.xml` 与 `COPY src`，并用多阶段构建只把最终 JAR 拷进 JRE 运行镜像。改造后改代码重打镜像从 6 分钟降到 15 秒以内。

#### 两年经验怎么答更像实战

可以这样答：“写 Dockerfile 我最关注三件事：**构建速度、镜像体积和安全性**。构建速度上遵循‘变动少的放前面、变动多的放后面’，比如 Java 项目先 `COPY pom.xml` 拉依赖再 `COPY src` 编译，或者配合 BuildKit 的 `--mount=type=cache` 复用 `.m2` 缓存；镜像体积和安全性上，必配 `.dockerignore` 防止把 `.git` 和 `.env` 塞进上下文，用多阶段构建把编译工具和源码留在 builder 阶段，指令上默认用 `COPY` 避开 `ADD` 的隐式解压和下载坑。”

---

### 今日动手练习建议

今天配合计划动手做两件小事，20 分钟就能验证透：
1. **Java + Docker 实操**：找你手头的任意一个 Spring Boot 小项目，给它写一份“先 `COPY pom.xml` 拉依赖、再 `COPY src` 编译”的多阶段 Dockerfile 和 `.dockerignore`，连续执行两次 `docker build`（第二次只改 Controller 里一行注释），亲眼看终端输出里依赖层出现 `CACHED`，感受耗时对比。
2. **Spring 链路实操**：在同一个项目里写一个最小 `Filter`、一个 `Interceptor` 和一个 `@Aspect` 切面，分别在进入和退出时打印一行日志，发一个正常请求和一个抛异常的请求，对照控制台打印顺序，验证 `Interceptor.postHandle` 抛异常不执行而 `afterCompletion` 一定会执行。
