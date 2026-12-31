import scrapy
from ACM_spiders.items import AcmdlItem

class MySpider(scrapy.spiders.Spider):
    name = 'article'
    allowed_domains = ['dl.acm.org']
    # 小规模测试：range(1, 2) 只爬第 1 页；正式爬取可改为 range(1, 20)
    start_urls = ['https://dl.acm.org/subject/ai?pageSize=50&sortBy=cited&startPage=%d&EpubDate=%%5B20210511%%20TO%%20230511%%5D&queryID=34/2F5459999869' % i for i in range(1, 2)]

    def parse(self, response):
        # 只跟进文章链接，跳过 proceedings
        for a in response.css("span.hlFld-Title a"):
            href = a.attrib.get("href", "")
            if href and "/doi/" in href and "/doi/proceedings/" not in href:
                yield response.follow(a, callback=self.parse_info)

    def parse_info(self, response):
        # 标题：h1[property="name"]（新结构）或 h1.citation__title（旧结构）
        title = response.css("h1[property='name'] ::text").getall()
        if not title:
            title = [response.css("h1.citation__title::text").get() or ""]
        title = " ".join(t.strip() for t in title if t and t.strip())

        # 出版：div.core-self-citation span[property="name"]
        pub = response.css("div.core-self-citation span[property='name']::text").get()
        if not pub:
            pub = response.css("span.epub-section__title::text").get()

        # 日期：span.core-date-published
        date = response.css("span.core-date-published::text").get()
        if not date:
            date = response.css("span.CitationCoverDate::text").get()

        # 作者：span[property="author"] 内 a[@title] 或 givenName+familyName
        author = response.xpath("//span[@property='author']//a[@title]/@title").extract()
        if not author:
            author = response.xpath("//span[@class='loa__author-name']/span/text()").extract()
        author = [a.strip() for a in author if a and a.strip() and "Info" not in a and "Claims" not in a]

        # 摘要：优先 section#abstract div[role="paragraph"]（ACM 新结构，完整摘要）
        abstract = ""
        paras = response.css("section#abstract div[role='paragraph'] ::text").extract()
        if paras:
            abstract = " ".join(t.strip() for t in paras if t and t.strip()).strip()
        if not abstract or len(abstract) < 50:
            abstract = " ".join(
                t.strip() for t in response.css("section.abstract ::text, div.abstractInFull ::text").extract()
                if t and t.strip()
            ).strip()

        yield {
            "title": title,
            "pub": pub or "",
            "date": date or "",
            "author": author,
            "abstract": abstract,
            "url": response.request.url,
        }