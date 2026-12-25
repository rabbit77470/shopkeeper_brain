"""
   导入 流程的md中图片处理节点：
   替换图片 url
   为图片 生成 摘要

"""
from pathlib import Path

from knowledge.processor.import_process.base import BaseNode, T
from knowledge.processor.import_process.exceptions import StateFieldError, FileProcessingError
from knowledge.processor.import_process.state import ImportGraphState
from dataclasses import dataclass

@dataclass
class ImageContext:
    """图片在 MD 中的上下文信息。"""
    heading: str      # 最近的章节标题
    pre_text: str     # 图片上方的正文内容
    post_text: str    # 图片下方的正文内容

@dataclass
class ImageInfo:
    """一张图片的完整信息。"""
    name: str                # 图片文件名
    path: str                # 图片完整路径
    context: ImageContext    # 在 MD 中的上下文

#-------------------1.md文件读取  备份--------------------------------------
class MdFileHandler:
    """md文件读取和保存的辅助类"""
    def __init__(self, logger, name):
        self.logger = logger
        self.name = name

    def read_md(self, state) -> tuple[str, Path, Path]:
        """ 读取md文件内容"""
        md_path = state.get("md_path","")
        if not md_path:
            raise StateFieldError(self.node_name,"md_path",str,"属性不存在")

        md_path_obj = Path(md_path)
        if not md_path_obj.exists():
            raise FileProcessingError("路径不存在",self.node_name)

        with open(md_path_obj, 'r', encoding='utf-8') as f:
            md_content = f.read()

        image_path_obj = md_path_obj.parent / "images"


        return md_content, md_path_obj, image_path_obj




#-----------2.图片的扫描-----------------------
class ImageScanner:
    """图片扫描的辅助类"""
    def __init__(self, logger, name):
        self.logger = logger
        self.name = name

#---------3.VLM生成图片摘要-----------------------
class VLMSummarizer:
    """VLM生成图片摘要的辅助类"""
    def __init__(self, logger, name):
        self.logger = logger
        self.name = name

#---------4.图片的上传于替换-----------------------
class ImageUploader:
    """图片上传的辅助类"""
    def __init__(self, logger, name):
        self.logger = logger
        self.name = name

class MarkDownImageNode(BaseNode):
    """md中图片处理节点"""
    name : str = "md_img_node"

    def __init__(self):
        super().__init__()
        self.md_file_handler = MdFileHandler(self.logger,self.name)
        self.image_scanner = ImageScanner(self.logger,self.name)
        self.vlm_summarizer = VLMSummarizer(self.logger,self.name)
        self.image_uploader = ImageUploader(self.logger,self.name)
    def process(self, state: ImportGraphState) -> ImportGraphState|dict:
        """md中图片处理处理流程
            借助于四个辅助类，完成图片的扫描、替换、摘要生成、上传和保存流程
        """

        #1.读取md文件的内容
        md_content,md_path_obj,image_path_obj = self.md_file_handler.read_md(state)
        if not image_path_obj.exists():
            state["md_content"]=md_content
            return state

        #2.进行图片扫描
        image_scanner = ImageScanner()

        #3.VLM生成图片摘要
        vlm_summarizer = VLMSummarizer()

        #4.上传图片到minio 并且 替换（摘要+url）
        image_uploader = ImageUploader()

        #5.新md文件保存
        self.md_file_handler.save_new_md_file()

        #6.更新state并返回结果数据

        return state