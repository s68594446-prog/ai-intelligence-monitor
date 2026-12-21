import httpx
import pytest

from app.daily_ai.contracts import StableStatus
from app.daily_ai.rss import RssDiscoveryAdapter, RssError
from app.web_discovery.contracts import SearchQuery


def test_redirect_loop_is_isolated_to_one_feed():
    def respond(request):
        if request.url.path == "/loop":
            return httpx.Response(302, headers={"Location": "/loop"})
        return httpx.Response(
            200,
            text="<rss><channel><item><title>Working feed</title>"
            "<link>https://feed.example/article</link></item></channel></rss>",
        )

    query = SearchQuery(
        query_id="rss_test", text="rss:fixture", variable="daily_cn_ai",
        purpose="rss_discovery", language="zh", time_range="48h", plan_version="test",
    )
    with httpx.Client(
        transport=httpx.MockTransport(respond), follow_redirects=True, max_redirects=3,
    ) as client:
        rss = RssDiscoveryAdapter(client=client)
        with pytest.raises(RssError) as caught:
            rss.fetch_feed(feed_name="loop", feed_url="https://feed.example/loop", max_items=5, query=query)
        assert caught.value.code == StableStatus.UPSTREAM_ERROR
        assert caught.value.detail == "TooManyRedirects"
        page = rss.fetch_feed(feed_name="healthy", feed_url="https://feed.example/rss", max_items=5, query=query)
        assert [hit.url for hit in page.results] == ["https://feed.example/article"]
        assert page.results[0].source_metadata["eligible_as_evidence"] is False
