"""
   导入 流程的入口节点：
   判断上传文件是 pdf还是md  走不同的流程
"""
import json
from pathlib import Path

from regex._regex_core import D

from knowledge.processor.import_process.base import BaseNode, T, setup_logging
from knowledge.processor.import_process.exceptions import ValidationError
from knowledge.processor.import_process.state import ImportGraphState


class EntryNode(BaseNode):
    """入口节点"""
    name : str = "entry_node"
    def process(self, state: ImportGraphState) -> ImportGraphState|dict:
        """入口节点处理流程"""
        import_file_path = state.get("import_file_path")
        file_dir = state.get("file_dir")

        if not import_file_path or not file_dir:
            raise ValidationError("数据校验失败","self.name")

        import_file_path_obj=Path(import_file_path)
        suffix = import_file_path_obj.suffix.lower()
        if suffix == ".pdf":
            state["is_pdf_read_enabled"] = True
            state["pdf_path"] = import_file_path
        elif suffix == ".md":
            state["is_md_read_enabled"] = True
            state["md_path"] = import_file_path
        else:
            raise ValidationError("文件类型暂不支持", "self.name")

        file_title = import_file_path_obj.stem
        state["file_title"] = file_title
        return state


#测试
if __name__ == "__main__":
    setup_logging()
    input_state = {
        "import_file_path": r"D:\28735\doc\万用表RS-12的使用.pdf",
        "file_dir": r"D:\28735\doc\output"

    }
    entry_node = EntryNode()
    node_state = entry_node(input_state)
    print(json.dumps(node_state,ensure_ascii=False,indent=4))
