"""
   导入 流程的切片向量化节点：

"""
from knowledge.processor.import_process.base import BaseNode, T
from knowledge.processor.import_process.state import ImportGraphState


class BgeEmbeddingChunksNode(BaseNode):
    """切片向量化节点"""
    name : str = "bge_embedding_node"
    def process(self, state: ImportGraphState) -> ImportGraphState|dict:
        """切片向量化节点处理流程"""
        return state