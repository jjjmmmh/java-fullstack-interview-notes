# notes

# Day 1 学习笔记

## 1. 大模型的 Chat Completions 接口为什么通常记不住上一轮？脚本为什么要自己保存 messages？

相当是一次普通的http调用，没有上下文，没有状态；自己保存message可以维护当前的上下文，避免当前会话丢失记忆

## 2. system、user、assistant 三种角色各负责什么？API Key 应该放在哪里，怎样避免被 git push 送进仓库？

system给大模型一个基础的角色设定，所有对话都会被这个设定影响；
user是用户，对用户的说话内容进行回答；
assistant是大模型的回复，记录上下文；
apikey放环境变量或者.env等，通过gitignore避免被推送

## 3. temperature 和 max_tokens 各控制什么？流式输出（SSE）和一次性返回完整结果，差别在哪里？

temperature控制答案准确性，越小越准确，越大越发散
max_tokens控制回复tokens上限，用来卡住长度和费用
流式输出通过sse接收一份份小小分片，一次性返回是一次性拿到完整回答
