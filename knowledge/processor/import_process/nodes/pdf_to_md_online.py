"""
需要登录官网：https://mineru.net/
#MINERU_API_TOKEN=xxx        操作系统环境变量中。
MINERU_BASE_URL=https://mineru.net/api/v4
"""
import json #处理json数据
import os #主要用来拼路径
import sys #用来设置标准输出编码
import shutil #高级文件操作，这里用来删除整个目录
import tempfile #临时文件（加密PDF解密后另存用）
import time #用来计时，休眠暂停
from pathlib import Path #路径对象，比字符串拼路径更安全，更方便
import zipfile #处理zip压缩包，用来解压。
import requests #发HTTP请求的第三方库（下载，上传，轮询都靠他）
from pypdf import PdfReader, PdfWriter #处理PDF（加密PDF解密预处理）

from knowledge.processor.import_process.base import BaseNode, T
from knowledge.processor.import_process.state import ImportGraphState, create_default_state


class PdfToMdNode(BaseNode):
    """
    节点：PDF转Markdown
    将PDF非结构化数据转换为Markdown结构化数据
    """
    #覆盖激烈的name属性，标识节点名称
    name = "pdf_to_md_online_node"

    def process(self, state: ImportGraphState) -> ImportGraphState:
        """
        必要参数：task_id,import_file_path,file_dir
        更新参数：md_path,md_content

        """
        #步骤1：校验PDF路径和输出目录
        pdf_path_obj,output_dir_obj = self._step_1_validate_paths(state)
        #步骤2：上传PDF至mineru并轮询解析结果,把上一部得到的PDF路径对象
        #传进去，返回zip下载链接字符串
        zip_url = self._step_2_upload_and_poll(pdf_path_obj)
        #步骤3：下载zip包并提取md文件
        #传入zip链接，输出目录，PDF的无后缀文件名，返回最终MD文件的路径字符串
        md_path = self._step_3_download_and_extract(zip_url,output_dir_obj,pdf_path_obj.stem)
        #步骤4：读取md的内容
        with open(md_path,"r",encoding="utf-8")as f:
            md_content = f.read()#把整个文件内容读成一个字符串
        #步骤5：更新state状态
        state["md_path"] = str(md_path)
        state["md_content"] = md_content

        return state
    def _step_1_validate_paths(self, state):
        """
        步骤1：检验PDF文件路径和输出目录
        核心职责：参数非空校验、路径转换、PDF文件有效性校验、 输出目录自动创建
        返回；合法的PDF文件path对象，输出目录path对象
        异常；参数缺失，文件无效
        """
        #1.参数非空校验
        pdf_path = state.get("import_file_path","").strip()
        local_dir = state.get("file_dir", "").strip()
        if not pdf_path:
            raise ValueError("缺失参数：pdf_path")
        if not local_dir:
            raise ValueError("缺失参数：local_dir")

        #2.转化为path对象统一处理路径
        #把字符串路径转成 Path 对象，之后用 / 拼路径、用 .absolute() 取绝对路径都更方便
        pdf_path_obj = Path(pdf_path)
        output_dir_obj = Path(local_dir)
        # 3、PDF文件有效性校验
        if not pdf_path_obj.exists():
            raise FileNotFoundError(f"PDF文件不存在，绝对路径：{pdf_path_obj.absolute()}")
        # 4、确保输出目录存在，不存在则递归创建
        if not output_dir_obj.exists():
            self.logger.info(f"输出目录不存在，自动创建：{output_dir_obj.absolute()}")
            output_dir_obj.mkdir(parents=True, exist_ok=True)

        return pdf_path_obj, output_dir_obj


    def _step_2_upload_and_poll(self, pdf_path_obj):
        """
        步骤2：上传PDF至MinerU并轮询解析任务状态
        核心流程：配置校验 → 获取上传链接 → 文件上传 → 任务轮询（直至完成/失败/超时）
        参数：pdf_path_obj-已校验的PDF Path对象
        返回：解析结果ZIP包下载链接full_zip_url
        异常：ValueError(配置缺失)、RuntimeError(请求/上传失败)、TimeoutError(任务超时)
        """
        # 1、参数校验
        if not self.config.mineru_base_url or not self.config.mineru_api_token:
            raise ValueError("MinerU配置缺失：请在 .env 文件中正确配置 MINERU_API_TOKEN 和 MINERU_BASE_URL 参数")
        self.logger.info(f"【配置校验】MinerU配置校验成功，开始处理文件：{pdf_path_obj.name}")
        # 1.5、加密PDF预处理：MinerU云端解析器无法解析加密PDF，空密码可解开的先解密另存临时文件
        upload_pdf_path, is_tmp_pdf = self._decrypt_if_needed(pdf_path_obj)
        # 2、从MinerU服务器获取上传链接
        token = self.config.mineru_api_token
        url = f"{self.config.mineru_base_url}/file-urls/batch"
        header = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }
        data = {
            "files": [
                {"name": pdf_path_obj.name}
            ],
            "model_version": "vlm"
        }
        self.logger.info(f"【获取上传链接】调用接口：{url}，请求参数：{data}")
        # 调用接口：获取上传url和任务的batch_id
        response = requests.post(url, headers=header, json=data)
        # 对响应结果进行校验
        # 先校验http状态
        if response.status_code != 200:
            raise RuntimeError(f"【获取上传链接】响应失败：状态码：{response.status_code}，响应结果：{response}")
        # 再校验业务码
        result = response.json()
        if result.get("code") != 0:
            raise RuntimeError(f"【获取上传链接】接口调用业务失败：返回数据：{result}")
        signed_url = result["data"]["file_urls"][0]
        batch_id = result["data"]["batch_id"]
        self.logger.info(f"【获取上传链接】成功：上传链接已生成，batch_id：{batch_id}")
        # 3、文件上传
        self.logger.info(f"【文件上传】开始上传PDF文件：{pdf_path_obj.name}")
        try:
            with open(upload_pdf_path, "rb") as f:
                res_upload = requests.put(signed_url, data=f)
                if res_upload.status_code != 200:
                    raise RuntimeError(f"【文件上传】上传失败：状态码：{res_upload.status_code}，响应结果：{res_upload}")
                print(f"【文件上传】成功！")
        finally:
            # 上传完成后清理解密临时文件
            if is_tmp_pdf:
                upload_pdf_path.unlink(missing_ok=True)
                self.logger.info(f"【临时文件】已清理解密临时文件：{upload_pdf_path}")
        # 4、轮询解析结果
        poll_url = f"{self.config.mineru_base_url}/extract-results/batch/{batch_id}"
        start_time = time.time()  # 记录开始时间
        timeout_seconds = 6000  # 最大超时时间
        poll_interval = 5  # 轮询间隔时间
        self.logger.info(f"【任务轮询】开始轮询解析结果，最大超时：{timeout_seconds}s，batch_id：{batch_id}")
        # 根据batch_id轮询任务状态直到成功"done"
        while True:
            elapsed_time = time.time() - start_time
            if elapsed_time > timeout_seconds:
                raise TimeoutError(f"【任务轮询】超时！任务处理超{timeout_seconds}秒，batch_id：{batch_id}")
            # 发起轮询请求，短超时10秒，异常则重试
            try:
                res_poll = requests.get(url=poll_url, headers=header, timeout=30)
            except Exception as e:
                self.logger.warning(f"【任务轮询】网络请求异常，{poll_interval}秒后重试：{str(e)}")
                time.sleep(poll_interval)
                continue
                # 处理HTTP响应错误
            if res_poll.status_code != 200:
                raise RuntimeError(f"【任务轮询】HTTP请求失败，状态码：{res_poll.status_code}，响应内容：{res_poll}")
                # 解析轮询结果，校验业务状态
            poll_data = res_poll.json()
            if poll_data["code"] != 0:
                raise RuntimeError(f"【任务轮询】业务错误，返回数据：{poll_data}")
            extract_results = poll_data["data"]["extract_result"]
            # 获取结果
            result_item = extract_results[0]
            data_state = result_item["state"]
            # 状态为 done
            if data_state == "done":
                self.logger.info(f"【任务轮询】解析任务完成！总耗时{int(elapsed_time)}s，bactch_id：{batch_id}")
                full_zip_url = result_item["full_zip_url"]
                self.logger.info(f"【任务轮询】返回ZIP包下载链接：{full_zip_url}")

                return full_zip_url
            elif data_state == "failed":
                err_msg = result_item.get("err_msg", "未知错误，无具体信息")
                raise RuntimeError(f"【任务轮询】解析任务失败！batch_id：{batch_id}，错误信息：{err_msg}")
            else:
                self.logger.info(
                    f"【任务轮询】处理中... 已耗时{int(elapsed_time)}s，状态：{data_state}， batch_id：{batch_id}")
                time.sleep(poll_interval)

    def _decrypt_if_needed(self, pdf_path_obj):
        """
        加密PDF预处理：MinerU云端解析器无法解析加密PDF（会返回retry limit reached）
        若PDF已加密但空密码可打开，则解密后另存为未加密临时文件用于上传
        参数：pdf_path_obj-PDF Path对象
        返回：(用于上传的PDF Path对象, 是否为临时文件)
        异常：RuntimeError(PDF设置了打开密码，无法解密)
        """
        reader = PdfReader(str(pdf_path_obj))
        if not reader.is_encrypted:
            return pdf_path_obj, False

        self.logger.info(f"【加密检测】PDF已加密，尝试空密码解密：{pdf_path_obj.name}")
        try:
            decrypt_result = reader.decrypt("")
        except Exception as e:
            raise RuntimeError(f"【加密检测】PDF解密失败：{pdf_path_obj.name}，错误：{e}")
        if not decrypt_result:
            raise RuntimeError(f"【加密检测】PDF设置了打开密码，无法处理，请更换文件：{pdf_path_obj.name}")

        # 重新写出为未加密PDF
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        tmp_file = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        tmp_path = Path(tmp_file.name)
        tmp_file.close()
        with open(tmp_path, "wb") as f:
            writer.write(f)
        self.logger.info(f"【加密检测】空密码解密成功，已生成未加密临时文件用于上传：{tmp_path}")
        return tmp_path, True

    def _step_3_download_and_extract(self, zip_url, output_dir_obj, pdf_stem):
        """
               步骤3：下载MinerU解析结果ZIP包并解压，提取目标MD文件
               核心流程：下载ZIP → 清理旧目录并解压 → 查找MD文件 → 重命名统一为PDF同名
               参数：zip_url-ZIP包下载链接；output_dir_obj-输出目录Path；pdf_stem-PDF无后缀纯名称
               返回：最终MD文件的字符串格式绝对路径
               异常：RuntimeError(下载失败)、FileNotFoundError(无MD文件)
        """
        # 1、下载ZIP包
        self.logger.info(f"【ZIP下载】开始下载ZIP包：{zip_url} ...")
        response = requests.get(zip_url)
        if response.status_code != 200:
            raise RuntimeError(f"【ZIP下载】ZIP包下载失败：状态码：{response.status_code}，响应结果：{response}")

        # 拼接ZIP包保存路径并保存
        zip_save_path = output_dir_obj / f"{pdf_stem}_result.zip"
        with open(zip_save_path, "wb") as f:
            f.write(response.content)
        self.logger.info(f"【ZIP下载】ZIP包下载成功：保存路径：{zip_save_path}")
        # 2、清空解压目录
        extract_target_dir = output_dir_obj / pdf_stem
        if extract_target_dir.exists():
            shutil.rmtree(extract_target_dir, ignore_errors=True)
            self.logger.info(f"【ZIP解压】已清空旧的解压目录：{extract_target_dir}")
        # 3、创建解压目录
        extract_target_dir.mkdir(parents=True, exist_ok=True)
        # 4、解压
        self.logger.info(f"【ZIP解压】开始解压ZIP包：{zip_save_path} ...")
        with zipfile.ZipFile(zip_save_path, "r") as zip_file_obj:
            zip_file_obj.extractall(extract_target_dir)
        self.logger.info(f"【ZIP解压】ZIP解压完成，解压目录：{extract_target_dir}")
        # 5、重命名
        self.logger.info(f"【MD重命名】找到MinerU生成的full.md文件")
        target_md_file = extract_target_dir / "full.md"
        self.logger.info(f"【MD重命名】开始将full.md文件进行重命名")
        new_md_path = target_md_file.with_name(f"{pdf_stem}.md")
        target_md_file.rename(new_md_path)
        self.logger.info(f"【MD重命名】重命名成功，文件名：{pdf_stem}.md")

        return str(new_md_path.absolute())

# ================================================================== #
#                        测试                                        #
# ================================================================== #
if __name__ == "__main__":
    # Windows控制台默认GBK编码，统一设置为UTF-8，避免打印中文/特殊符号报错
    sys.stdout.reconfigure(encoding="utf-8")
    # 获取项目所在路径

    # 组装文件的绝对路径
    pdf_path = os.path.join(r"D:\28735\doc\hak180产品安全手册.pdf")
    # 组装输出路径
    local_dir = os.path.join(r"D:\28735\doc\output")
    # 当前节点图状态初始值
    init_state = create_default_state(
        task_id="task_001",
        import_file_path=pdf_path,
        file_dir=local_dir
    )
    # 执行节点的业务调用
    node_pdf_to_md = PdfToMdNode()
    final_state = node_pdf_to_md(init_state)
    print(json.dumps(final_state, indent=4,ensure_ascii=False))


