"""
   导入 流程的pdf转为wd节点：

"""
from knowledge.processor.import_process.base import BaseNode, T
from knowledge.processor.import_process.state import ImportGraphState


class PdfToMdNode(BaseNode):
    """pdf转md节点"""
    name : str = "pdf_to_md_node"
    def process(self, state: ImportGraphState) -> ImportGraphState|dict:
        """PDF转md文档处理流程"""
        return state