"""
   导入 流程的pdf转为wd节点：

"""
import json
import shutil
import subprocess
import zipfile

from knowledge.processor.import_process.base import BaseNode, T, setup_logging
from knowledge.processor.import_process.exceptions import ValidationError, FileProcessingError, PdfConversionError
from knowledge.processor.import_process.nodes.entry import EntryNode
from knowledge.processor.import_process.state import ImportGraphState
from pathlib import Path


class PdfToMdNode(BaseNode):
    """pdf转md节点"""
    name : str = "pdf_to_md_node"
    def process(self, state: ImportGraphState) -> ImportGraphState|dict:
        """PDF转md文档处理流程"""
        #1.数据校验
        import_file_path_obj,file_dir_obj = self._validate_state_input_path(state)
        #2.执行mineru转换
        code = self._execute_mineru(import_file_path_obj, file_dir_obj)
        if code != 0:
            raise PdfConversionError("PDF转换markdown失败", self.name)

        #3.解压结果zip并获取md路径
        md_path = self._extract_mineru_zip(import_file_path_obj, file_dir_obj)
        #4.更新state
        state["md_path"] = str(md_path)
        #5.返回
        return state

    def _validate_state_input_path(self, state: ImportGraphState) -> tuple[Path, Path]:
        import_file_path = state.get("import_file_path","")


        if not import_file_path :
            raise ValidationError("import_file_path参数不存在",self.name)

        import_file_path_obj = Path(import_file_path)
        if not import_file_path_obj.exists():#是否为有效路径
            raise FileProcessingError("PDF文件不存在", self.name)

        file_dir = state.get("file_dir", "")
        if not file_dir:
            file_dir = import_file_path_obj.parent #降级处理

        file_dir_obj = Path(file_dir)
        return import_file_path_obj, file_dir_obj

    def _execute_mineru(self, import_file_path_obj: Path, file_dir_obj: Path):
        """执行mineru转换,将pdf转换为md"""
        print(f"Executing mineru on {import_file_path_obj} and saving to {file_dir_obj}")
        proc = subprocess.Popen(
            args=[
                "mineru-kit",
                "parse",
                str(import_file_path_obj),
                "-o",
                str(file_dir_obj),
                "--tier",
                "standard",
                "--format",
                "zip"
            ],
            stdout=subprocess.PIPE,  # 捕获标准输出
            stderr=subprocess.STDOUT,  # 合并错误到标准输出
            text=True,
            encoding="utf-8",
            errors="replace",  # 遇到乱码时替换
            bufsize=1  # 行缓冲，实时输出
        )

        for line in proc.stdout:
            print(line.rstrip())

        return_code = proc.wait()
        return return_code

    def _extract_mineru_zip(self, import_file_path_obj: Path, file_dir_obj: Path) -> Path:
        """解压mineru输出zip,外置图片素材,返回md路径"""
        zip_path = file_dir_obj / (import_file_path_obj.stem + ".zip")
        extract_dir = file_dir_obj / import_file_path_obj.stem
        if extract_dir.exists():
            shutil.rmtree(extract_dir)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(extract_dir)
        zip_path.unlink()

        md_path = self._get_md_path(import_file_path_obj, file_dir_obj)
        (extract_dir / "markdown.md").rename(md_path)
        return md_path

    def _get_md_path(self, import_file_path_obj, file_dir_obj):
        """获取pdf转换为md之后md的完整路径"""

        return file_dir_obj / import_file_path_obj.stem / (import_file_path_obj.stem + ".md")


#测试
if __name__ == "__main__":
    setup_logging()
    input_state = {
        "import_file_path": r"D:\28735\doc\万用表RS-12的使用.pdf",
        "file_dir": r"D:\28735\doc\output"

    }
    current_node = PdfToMdNode()
    node_state = current_node(input_state)
    print(json.dumps(node_state,ensure_ascii=False,indent=4))
