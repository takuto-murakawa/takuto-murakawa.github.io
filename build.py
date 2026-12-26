#!/usr/bin/env python3
"""No-dependency static site generator. Generated pages go to _dist/."""
from __future__ import annotations
import argparse
import datetime as dt
import html
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import urlsplit, quote
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent
OUT = ROOT / '_dist'
CONF = json.loads((ROOT / '_site_config.json').read_text(encoding='utf-8'))
parser = argparse.ArgumentParser()
parser.add_argument('--base-path', default='', help='e.g. /repository (leave blank for local preview)')
parser.add_argument('--site-url', default='', help='e.g. https://username.github.io')
parser.add_argument('--preview-drafts', action='store_true', help='Only for LOCAL_PREVIEW: include unpublished reports for review')
args = parser.parse_args()
BASE = ('/' + args.base_path.strip('/')) if args.base_path.strip('/') else ''
ORIGIN = args.site_url.rstrip('/')
if ORIGIN and (not urlsplit(ORIGIN).scheme == 'https' or not urlsplit(ORIGIN).netloc):
    raise SystemExit('--site-url must be an HTTPS URL')


def h(v): return html.escape(str(v or ''), quote=True)

def path(url='/'):
    url = '/' + str(url).lstrip('/')
    return (BASE + url) or '/'

def absolute(url='/'):
    return (ORIGIN + path(url)) if ORIGIN else ''

def link(text, url, class_name='', external=False):
    attrs = ' target="_blank" rel="noopener noreferrer"' if external else ''
    cls = f' class="{h(class_name)}"' if class_name else ''
    return f'<a href="{h(url)}"{cls}{attrs}>{h(text)}</a>'

NAV = [('どんな人？','/about/','about'),('何を考えてる？','/ideas/','ideas'),('議会で何してる？','/council/','council'),('遊んで学ぶ','/games/','games'),('お問い合わせ','/contact/','contact')]


def json_ld(data):
    """Machine-readable identity only; never hide keyword text in the visual DOM."""
    serialized = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return '<script type="application/ld+json">' + serialized + '</script>'


def person_identity():
    """Public identity variants that describe the person who actually appears on this site."""
    person = {
        '@type': 'Person',
        'name': '村川拓人',
        'alternateName': ['村川たくと', 'むらかわたくと', 'むらかわ拓人'],
        'jobTitle': '佐渡市議会議員',
        'description': '佐渡市議として佐渡で議会活動に取り組む地方議員。',
        'affiliation': {'@type': 'Organization', 'name': '佐渡市議会'},
        'workLocation': {'@type': 'Place', 'name': '新潟県佐渡市'},
        'sameAs': [CONF['x_url'], CONF['facebook_url'], CONF['instagram_url']],
    }
    if ORIGIN:
        person['@id'] = absolute('/about/') + '#person'
        person['url'] = absolute('/about/')
    return person


def identity_metadata(page):
    person = person_identity()
    if page == 'home':
        data = {'@context': 'https://schema.org', '@type': 'WebSite',
                'name': '村川たくと公式サイト', 'inLanguage': 'ja', 'about': person}
        if ORIGIN:
            data['url'] = absolute('/')
    elif page == 'about':
        data = {'@context': 'https://schema.org', '@type': 'ProfilePage', 'mainEntity': person}
        if ORIGIN:
            data['url'] = absolute('/about/')
    else:
        raise ValueError('Unsupported identity metadata page')
    return json_ld(data)


def layout(*, title, desc, body, current='', url='/', extra_head='', noindex=False):
    # Search-facing titles only. Keep visible headings, branding, and text untouched.
    if title == '村川たくと':
        ttl = '村川拓人（村川たくと）｜佐渡市議会議員 公式ホームページ'
    elif title == 'どんな人？':
        ttl = 'プロフィール・経歴｜村川拓人（村川たくと）・佐渡市議会議員'
    else:
        ttl = f'{title}｜村川拓人（村川たくと）'
    nav = ''.join(f'<a href="{h(path(to))}"{(" aria-current=\"page\"" if key == current else "")}>{h(name)}</a>' for name,to,key in NAV)
    canonical = f'<link rel="canonical" href="{h(absolute(url))}">' if ORIGIN else ''
    sharing = (f'<meta property="og:url" content="{h(absolute(url))}">\n' if ORIGIN else '')
    sharing += (f'<meta property="og:image" content="{h(absolute("/assets/og.png"))}">\n' if ORIGIN else '')
    robot = '<meta name="robots" content="noindex,follow">' if noindex else ''
    script_url = path('/assets/site.js')
    if url == '/council/past/':
        script_url += '?v=' + hashlib.sha256((ROOT / 'assets/site.js').read_bytes()).hexdigest()[:12]
    # Compact return-to-top button on all site pages; standalone games use separate HTML.
    back_to_top = (
        '<button type="button" class="council-back-to-top" data-back-to-top hidden '
        'aria-label="ページの先頭へ戻る" title="ページの先頭へ戻る">'
        '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
        '<path d="m6 14 6-6 6 6" fill="none" stroke="currentColor" '
        'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg></button>'
    )
    return f'''<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{h(ttl)}</title><meta name="description" content="{h(desc)}">{canonical}{robot}
<meta name="theme-color" content="#fffdf6"><meta property="og:type" content="website"><meta property="og:site_name" content="村川たくと公式サイト"><meta property="og:title" content="{h(ttl)}"><meta property="og:description" content="{h(desc)}">{sharing}
<meta name="twitter:card" content="summary_large_image"><link rel="icon" href="{h(path('/assets/favicon.png'))}" type="image/png"><link rel="apple-touch-icon" href="{h(path('/assets/apple-touch-icon.png'))}"><link rel="stylesheet" href="{h(path('/assets/site.css'))}">
{extra_head}</head><body><a class="skip" href="#main">本文へ移動</a>
<header class="site-header"><div class="wrap header-inner">
<a class="brand" href="{h(path('/'))}" aria-label="村川たくと トップページ"><span class="brand-icon" aria-hidden="true"><img src="{h(path('/assets/brand-mark.png'))}" alt="" width="44" height="44" decoding="async"></span><span class="brand-name"><span class="brand-sup">佐渡市議会議員</span>村川たくと</span></a>
<button type="button" class="menu-toggle" data-menu-toggle aria-expanded="false" aria-controls="main-nav" aria-label="メニューを開閉する">☰ メニュー</button>
<nav class="site-nav" data-site-nav id="main-nav" aria-label="メインメニュー">{nav}</nav></div></header>
<div class="site-scroll-progress" aria-hidden="true"></div><main id="main">{body}</main>
<footer class="site-footer"><div class="wrap"><div class="footer-top"><div><div class="footer-heading">村川たくと</div><div style="font-size:13px">佐渡の未来を開拓！！</div></div><nav class="footer-nav" aria-label="フッターメニュー">{''.join(link(name,path(to)) for name,to,_ in NAV)} {link('個人情報の取り扱い',path('/privacy/'))}</nav></div><div class="footer-bottom"><span>© 村川たくと</span></div></div></footer>{back_to_top}<script src="{h(script_url)}" defer></script></body></html>'''


def write_page(url, text):
    relative = url.strip('/')
    target = OUT / relative / 'index.html' if relative else OUT / 'index.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding='utf-8')
    return url


def hero():
    portrait = CONF.get('photo','').lstrip('/')
    if portrait:
        if not (ROOT / portrait).is_file():
            raise ValueError(f'指定した写真が見つかりません：{portrait}')
        photo = f'<img src="{h(path("/" + portrait))}" alt="佐渡市議会議員・村川たくと" fetchpriority="high" decoding="async">'
        artclass = 'hero-art photo'
    else:
        photo = f'<img src="{h(path("/assets/hero-art.svg"))}" alt="島と海をイメージしたイラスト" fetchpriority="high" decoding="async">'
        artclass = 'hero-art'
    return f'''<section class="hero" aria-labelledby="home-title"><div class="wrap hero-inner">
<div class="hero-text"><span class="hero-pill">佐渡市議会議員</span><h1 class="hero-name" id="home-title">村川たくと<span class="dot">。</span></h1><p class="hero-catch">佐渡の未来を開拓！！</p></div>
<div class="{artclass}">{photo}<span class="art-stamp">SADO / TAKUTO MURAKAWA</span></div></div></section>'''


def social_links():
    """Share the exact same accessible SNS cards across home, profile and contact."""
    sns = [
        ('𝕏','X',CONF['x_url'],'social-x'),
        ('f','Facebook',CONF['facebook_url'],'social-facebook'),
        ('◎','Instagram',CONF['instagram_url'],'social-instagram')]
    links = ''.join(f'<a class="social-link" href="{h(url)}" target="_blank" rel="noopener noreferrer" aria-label="{h(label)}を開く（外部サイト）"><span class="social-icon {ic}" aria-hidden="true">{symbol}</span><span>{h(label)}</span></a>' for symbol,label,url,ic in sns)
    return f'<div class="social-grid">{links}</div>'


def social_home():
    return f'<section class="wrap top-social" aria-labelledby="sns-title"><div class="section-kicker">FOLLOW</div><h2 class="section-title" id="sns-title">SNSはこちら</h2>{social_links()}</section>'

GAMES = [
    dict(name='島おこし！ミライ島',kind='島づくりシミュレーション',description='島の人口や仕事，暮らしを考えながら，6年間（24ターン）の島づくりに挑戦。',img='game-island.svg',url='/games/mirai-island/',number='01',open_new_tab=True)]



def games_cards():
    result = ''
    for game in GAMES:
        open_new_tab = game.get('open_new_tab', False)
        tab_attrs = ' target="_blank" rel="noopener noreferrer"' if open_new_tab else ''
        accessible_label = f"{game['name']}を遊ぶ"
        action_label = '遊んでみる'
        result += f'''<a class="game-card" href="{h(path(game['url']))}"{tab_attrs} aria-label="{h(accessible_label)}"><div class="game-visual"><img src="{h(path('/assets/'+game['img']))}" loading="lazy" alt="" decoding="async"></div><div class="game-info"><div class="game-category">{h(game['kind'])}</div><h3 class="game-title">{h(game.get('short_name',game['name']))}</h3><p class="game-desc">{h(game['description'])}</p><span class="game-action">{h(action_label)} <span aria-hidden="true">↗</span></span></div></a>'''
    return result


def home_page(reports):
    more = ''.join(f'<a class="more-link" href="{h(path(to))}">{h(label)} <span aria-hidden="true">→</span></a>' for label,to in [('どんな人？','/about/'),('何を考えてる？','/ideas/'),('議会で何してる？','/council/')])
    if reports:
        latest = reports[0]
        label = f'{latest["title"]}の報告を読む →'
        report_link = link(label, path(latest['url']), 'latest-report-btn')
        summary = (latest.get('summary') or '').strip()
    else:
        report_link = link('議会報告の一覧を見る →', path('/council/'), 'latest-report-btn')
        summary = ''
    summary_html = f'<p class="section-desc">{h(summary)}</p>' if summary else ''
    latest_link = f'{summary_html}<p class="latest-council-link">{report_link}</p>'
    body = hero()+social_home()+f'''<section class="wrap home-games" aria-labelledby="home-games-title"><div class="section-head"><div><div class="section-kicker">PLAY & LEARN</div><h2 class="section-title" id="home-games-title">遊んで学ぶ</h2><p class="section-desc">登録不要・無料。スマホでも遊べます。</p></div></div><div class="game-grid">{games_cards()}</div></section><section class="wrap home-more" aria-labelledby="more-title"><div class="section-kicker">MORE</div><h2 class="section-title" id="more-title">もっと見る</h2>{latest_link}<div class="more-links">{more}</div></section>'''
    return layout(title='村川たくと',desc=CONF['description'],body=body,url='/',extra_head=identity_metadata('home'))


def heading(label,title,lead,period=''):
    date_html = f'<span class="date">{h(period)}</span>' if period else ''
    return f'<section class="wrap page-top"><div class="eyebrow">{h(label)}{date_html}</div><h1 class="page-title">{h(title)}</h1><p class="page-lead">{h(lead)}</p></section>'


def about_page():
    # Source: existing public biography; company/facility names are not disclosed. Work history is explicitly permitted by user.
    milestones = [
        ('1989','佐渡で生まれる','7月16日，旧両津市で生まれました。'),
        ('学校時代','両津で育つ','夷保育園，両津小学校，南中学校を経て，両津高等学校へ。'),
        ('2008','社会人として働き始める','インフラ関連の企業に事務職として入社。石油・ガス，保税，港湾・船舶などに関わる仕事を経験しました。'),
        ('2011年〜','労働組合での活動','2011年に青年部役員となり，その後，労働組合の支部副委員長を経て，連合新潟・下越地域協議会で青年女性委員を務めました。'),
        ('2018','佐渡へ戻る','佐渡に戻り，防災・環境・防火・管財・広報などの業務に携わりました。'),
        ('2019','佐渡支部の執行委員長','2019年から2023年まで，労働組合の佐渡支部執行委員長を務めました。連合新潟・佐渡地域協議会の副議長も歴任しました。'),
        ('2022','放送大学に入学','教養学部・心理と教育コースで，心理学や教育，福祉などを学びました。'),
        ('2024','佐渡市議会議員に初当選','市議会での活動を始めました。'),
        ('2026','放送大学を卒業','教養学部・心理と教育コースを卒業しました。'),
    ]
    timeline = ''.join(f'<li class="timeline-item"><span class="timeline-date">{h(y)}</span><div class="timeline-text"><h3>{h(title)}</h3><p>{h(description)}</p></div></li>' for y,title,description in milestones)
    # Qualification cards: one tall combined card at left, two stacked at right.
    # Keep all fourteen names/grades from Ver.1.34 without adding a degree as a credential.
    qualifications = [
        ('安全・環境／設備・技術',[
            '公害防止管理者（水質関係第1種）',
            '脱炭素経営アドバイザー',
            '危険物取扱者（甲種）',
            '第1種衛生管理者',
            '消防設備士（乙種6類）',
            '甲種防火管理者',
            '高圧ガス製造保安責任者（乙種化学）',
            '第二種電気工事士',
            'スマートマスター',
        ]),
        ('心理・教育・実務',[
            '認定心理士',
            '生涯学習コーディネーター',
            '秘書技能検定 準1級',
        ]),
        ('文化・趣味',[
            '日本将棋連盟 初段',
            'ラーメンプロフェッサー',
            'アロマテラピー検定1級',
        ]),
    ]
    # The ramen title has a brief, smaller annotation; other credentials remain plain text.
    qual_html = ''
    for label, items in qualifications:
        list_items = ''
        for item in items:
            if item == 'ラーメンプロフェッサー':
                contents = f'{h(item)} <small class="credential-detail">（日本ラーメンファンクラブの最上位資格）</small>'
            else:
                contents = h(item)
            list_items += f'<li>{contents}</li>'
        qual_html += f'<div class="qualification-group"><h3>{h(label)}</h3><ul>{list_items}</ul></div>'
    body = heading('PROFILE','どんな人？','1989年7月16日，佐渡（旧両津市）生まれ。') + f'''<section class="wrap profile-main">
<div class="profile-intro">
  <div class="panel soft profile-basic"><span class="eyebrow">ABOUT</span><h2>村川たくと</h2><dl class="profile-facts"><div><dt>生年月日</dt><dd>1989年7月16日</dd></div><div><dt>出身</dt><dd>新潟県佐渡市（旧両津市）</dd></div><div><dt>市議会議員</dt><dd>2024年 初当選・1期目</dd></div><div><dt>党派</dt><dd>無所属</dd></div><div><dt>会派</dt><dd>リベラル佐渡</dd></div></dl></div>
  <div class="panel warm profile-intro-note"><h2>佐渡で育って，いまも佐渡で。</h2><p>両津小学校，南中学校，両津高校を卒業。島外で働いたのち，2018年に佐渡へ戻りました。</p><p>社会でさまざまな経験を重ねる中で，差別や偏見など，世の中には理不尽なことが少なくないと感じてきました。正直者が報われ，誰もが自分の可能性を信じて前に進める社会にしたい。そんな思いを抱き続けてきました。</p><p>2024年，その思いを行動に移し，皆さまに支えていただき，佐渡市議会議員に初当選しました。</p></div>
</div>
<section class="profile-section"><div class="profile-section-heading"><span class="eyebrow">HISTORY</span><h2>これまでの歩み</h2></div><ol class="profile-timeline">{timeline}</ol></section>
<section class="profile-section profile-details"><div class="profile-section-heading"><span class="eyebrow">ACTIVITIES</span><h2>議会での活動</h2></div><div class="profile-roles"><div class="panel"><h3>総務文教常任委員会</h3><p>副委員長</p></div><div class="panel"><h3>議会広報特別委員会</h3><p>委員長</p></div></div><p class="smallnote">役職は2026年9月時点のものです。</p>
<div class="past-committees" aria-label="所属委員会の記録"><h3>所属委員会の記録</h3><dl><div><dt>2024〜2026年</dt><dd>市民厚生常任委員会，議会広報特別委員会</dd></div><div><dt>2025年・2026年</dt><dd>決算審査特別委員会</dd></div></dl></div>
<div class="profile-sns panel"><div><h3>日々の活動はSNSでも</h3><p>議会のことや日々のできごとを投稿しています。</p></div>{social_links()}</div></section>
<section class="profile-section profile-activities" aria-labelledby="activities-title">
  <div class="profile-section-heading"><span class="eyebrow">IN THE COMMUNITY</span><h2 id="activities-title">こんな活動も</h2></div>
  <div class="activity-photo-grid">
    <figure class="activity-photo-card"><img src="{h(path('/assets/activity-beach.webp'))}" alt="佐渡の海岸で，ごみ拾いの道具とごみ袋を持っている様子" loading="lazy" decoding="async" width="540" height="540"><figcaption>海岸清掃</figcaption></figure>
    <figure class="activity-photo-card"><img src="{h(path('/assets/activity-blood-donation.webp'))}" alt="献血ルームの椅子に座って献血している様子" loading="lazy" decoding="async" width="1000" height="1000"><figcaption>献血</figcaption></figure>
    <figure class="activity-photo-card"><img src="{h(path('/assets/activity-walking-event.webp'))}" alt="大山祇神社で衣装を着てウォーキングイベントに参加したときの様子" loading="lazy" decoding="async" width="660" height="660"><figcaption>衣装を着てウォーキングイベントに参加</figcaption></figure>
  </div>
</section>
<section class="profile-section profile-personal" aria-label="趣味・特技・好きなものと経験したこと">
  <div class="personal-grid">
    <section class="personal-card personal-likes" aria-labelledby="likes-title">
      <div class="personal-icon" aria-hidden="true">♡</div><h2 id="likes-title">趣味・特技・好きなもの</h2>
      <ul class="personal-tags"><li>将棋（観戦）</li><li>読書</li><li>昭和の懐メロ</li><li>佐渡の魚・山野菜</li><li>動物（特に猫）</li><li>ラーメン</li><li>焼き鳥</li><li>佐久間宣行プロデュースアイドル「ラフ×ラフ」<br><span style="white-space:nowrap">（日比野芽奈推し）</span></li></ul>
    </section>
    <section class="personal-card personal-experiences" aria-labelledby="experiences-title">
      <div class="personal-icon" aria-hidden="true">↗</div><h2 id="experiences-title">経験したこと</h2>
      <div class="experience-groups">
        <div class="experience-group"><h3>燃料・港湾・船舶</h3><ul class="experience-list">
          <li>石油やガスの受入れや貯蔵管理に関する業務</li>
          <li>保税蔵置場や地方税に関する業務</li>
          <li>船舶，港湾，陸上設備の保全に関する業務</li>
          <li>計量設備，計算機に関する業務</li>
        </ul></div>
        <div class="experience-group"><h3>防災・安全・環境</h3><ul class="experience-list">
          <li>国民保護，港湾BCP（災害時に港の機能を維持・早期再開するための計画），非常災害対策に関する業務</li>
          <li>公害対策，海洋汚染防止，防火などの安全管理</li>
          <li>2012年，新潟東港でのロシア船沈没事故に伴い，海上に漏れた油の回収や施設の防護に従事</li>
          <li>2022年，佐渡の大雪でのインフラ復旧支援と，新潟県・佐渡市との情報連絡</li>
        </ul></div>
        <div class="experience-group"><h3>事務・労務・お客さま対応</h3><ul class="experience-list">
          <li>庶務，労務，労使間の調整</li>
          <li>契約変更などのお客さま対応</li>
          <li>財産管理，損害賠償・和解に関する調整</li>
        </ul></div>
        <div class="experience-group"><h3>広報・業務改善</h3><ul class="experience-list">
          <li>広報対応や地域のボランティア活動への協力</li>
          <li>Excelマクロを使った作業の自動化や業務改善</li>
          <li>生成AIを活用した情報整理や業務の効率化</li>
        </ul></div>
      </div>
    </section>
  </div>
</section>
<section class="profile-section qualification-section" aria-labelledby="qualifications-title"><div class="profile-section-heading"><span class="eyebrow">QUALIFICATIONS</span><h2 id="qualifications-title">資格・検定など</h2></div><div class="qualification-grid">{qual_html}</div></section>
</section>'''
    return layout(title='どんな人？',desc='村川拓人（村川たくと）のプロフィール。佐渡での生い立ち、これまでの歩み、趣味・特技・好きなもの、経験、資格・検定などを紹介します。',body=body,current='about',url='/about/',extra_head=identity_metadata('about'))


def ideas_page():
    """Six equally presented policy fields, followed by a brief philosophy note.

    This page describes directions and questions; council actions and meeting records
    remain on their own pages. Wording confirmed by the site owner, October 2026.
    """
    principles = [
        (
            '01', '社会福祉の充実と差別の撤廃',
            '必要な支援が届き，誰もが自分らしく暮らせる佐渡へ。',
            [
                '医療や介護を島内で支え続けるためには，利用する人の安心と，現場で働く人の環境の両方が大切です。',
                '障がいの有無や性のあり方などによる差別や偏見をなくし，必要なときに安心して相談できる環境をつくりたいと考えています。'
            ]
        ),
        (
            '02', '防災',
            '島の条件を踏まえた，実際に使える備えを。',
            [
                '原子力災害が起きたとき，島外へ避難する船や港をどう確保するのか。UPZ（原発からおおむね30km圏）外である佐渡の放射線監視や避難体制には，まだ検討すべき課題があります。',
                '2022年の大雪の経験や，ペットとの避難なども踏まえ，公助・共助・自助を組み合わせた備えを考えます。'
            ]
        ),
        (
            '03', 'インフラ・環境',
            '環境への配慮と，暮らしを支える現実的な選択を。',
            [
                '水道施設の再編では，地域ごとの水質の違いも踏まえて考える必要があります。島内でのエネルギー生産や森林資源の活用についても，事業を続けられるかどうかが重要です。',
                '脱炭素を進めるうえでも，安全性，安定供給，費用，環境への影響を丁寧に検証し，将来にわたって維持できる仕組みを考えます。'
            ]
        ),
        (
            '04', '産業・文化',
            '企業も働く人も，ともに前へ進める佐渡に。',
            [
                '若者が佐渡で働き続けたり，島へ戻ってきたりするには，仕事の選択肢と所得の向上が欠かせません。',
                '企業が利益を生み出すことと，働く人の所得や権利を守ることを両立させたいと考えています。',
                '佐渡産品の販路を広げることや，地域の祭りや文化を次の世代につなぐことも大切です。'
            ]
        ),
        (
            '05', '子育て・学校教育',
            '子どもたちが，自分の将来を描ける教育を。',
            [
                '子どもたちに「なぜこれを勉強するのか」が伝わり，一つの教科にとらわれず，さまざまな切り口から物事を見る目を養える環境をつくりたいと考えています。自らの力で夢をかなえられる教育のあり方を考えています。',
                '学校と地域のつながりを深めるとともに，学校施設の環境，教職員の働き方，保護者の負担にも目を向け，安心して学び育つことのできる環境を考えます。'
            ]
        ),
        (
            '06', '生涯学習・生きがい',
            '島にいても，いくつになっても，新しいことに挑戦できる。',
            [
                '通信制大学などを活用すれば，佐渡に暮らしながら学び直すこともできます。そうした機会をもっと身近なものにしたいと考えています。',
                '学校を卒業してからも，仕事や趣味，地域活動を通じて学び続け，学んだことや得意なことを生かせる佐渡にしたいと考えています。年齢に関係なく，それぞれが生きがいを持てる地域を目指します。'
            ]
        ),
    ]
    cards = ''.join(
        f'<article class="principle-card"><div class="principle-card-top">'
        f'<span class="principle-n" aria-hidden="true">{h(no)}</span><h3>{h(title)}</h3></div>'
        f'<p class="principle-catch">{h(catch)}</p>'
        f'<div class="principle-copy">{"".join(f"<p>{h(p)}</p>" for p in paras)}</div></article>'
        for no,title,catch,paras in principles
    )
    intro = ('佐渡で暮らし続けていくためには，医療や交通，仕事，教育など，さまざまな課題があります。'
             '一人ひとりの選択肢を広げ，佐渡で自分らしく暮らせるように，'
             '地域の実情に合った政策を考えています。')
    body = heading('IDEAS','何を考えてる？',intro) + f"""<section class="wrap policy-page">
    <section class="policy-section" aria-labelledby="principle-title">
      <div class="policy-section-heading"><span class="eyebrow">POLICY</span><h2 id="principle-title">大切にしている6つのこと</h2></div>
      <div class="principle-grid">{cards}</div>
    </section>
    <section class="policy-thinking" aria-labelledby="thinking-title">
      <div class="eyebrow">THINKING</div><h2 id="thinking-title">考え方の根っこ</h2>
      <p class="thinking-lead">誰もが自分らしく生きられ，誰の権利も侵害されない社会へ。</p>
      <p>人それぞれ，考え方も，価値観も，望む生き方も違います。その違いを尊重しながら，お互いの自由と権利を守れる社会であってほしいと思っています。</p>
      <p>ルールや制度には，人の自由を制約する側面もあれば，権利を守る役割もあります。</p>
      <p>だからこそ，一つの立場や考え方だけで判断せず，異なる意見にも耳を傾けながら，守るべきものは守り，変えるべきところは変えていきたいと考えています。</p>
    </section>
    </section>"""
    return layout(title='何を考えてる？',desc='佐渡市議会議員・村川拓人（村川たくと）の政策と考え方。佐渡の防災、原子力災害時の島外避難、医療・福祉、水道などのインフラ、産業、教育や生涯学習について紹介します。',body=body,current='ideas',url='/ideas/')


def report_data():
    files = sorted((ROOT/'content/reports').glob('*.json'))
    reports=[]
    seen=set()
    for f in files:
        data=json.loads(f.read_text(encoding='utf-8'))
        if not data.get('published',False) and not args.preview_drafts: continue
        date = data.get('date','')[:10]
        try: dt.date.fromisoformat(date)
        except ValueError: raise ValueError(f'報告の日付が正しくありません：{f.name}')
        slug=date[:7]
        if slug in seen:
            raise ValueError(f'同じ年月の公開報告が複数あります：{slug}。一つに統合してください。')
        seen.add(slug)
        reports.append(dict(data,slug=slug,url=f'/council/{slug}/', preview_only=not data.get('published',False)))
    reports.sort(key=lambda a:a['date'],reverse=True)
    return reports


def meeting_range(keys):
    def fmt(k):
        y, m = k.split('-')
        return f'{y}年{int(m)}月'
    return fmt(min(keys)) + '〜' + fmt(max(keys))


def report_video_url(report):
    for item in report.get('links', []):
        url = item.get('url', '')
        if url.startswith(('https://www.youtube.com/watch?', 'https://youtube.com/watch?', 'https://youtu.be/')):
            return url
    return ''


def question_index(reports):
    """Keep original items, links and IDs intact. Extend with per-meeting files."""
    root=ROOT/'content/past-questions'
    legacy=json.loads((root/'2024-2026.json').read_text(encoding='utf-8'))
    categories=json.loads((root/'categories.json').read_text(encoding='utf-8'))
    tags=categories['assignments']
    entries=legacy['questions']
    original_ids={q['id'] for q in entries}
    if len(original_ids)!=len(entries) or original_ids!=set(tags):
        raise ValueError('既存の質問とカテゴリの対応を確認してください')
    meetings={r['slug']:r for r in reports}
    for filename in sorted((root/'meetings').glob('*.json')):
        key=filename.stem
        if key not in meetings:
            continue
        meeting=meetings[key]
        new=json.loads(filename.read_text(encoding='utf-8'))
        date=dt.date.fromisoformat(meeting['date'])
        anchors={t['anchor'] for t in meeting['topics'] if t.get('anchor')}
        video=report_video_url(meeting)
        for item in new['questions']:
            ident=item['id']
            if ident in tags or not ident.startswith(key+'-') or not re.fullmatch(r'[0-9-]+',ident):
                raise ValueError(f'質問IDが不正か重複しています {ident}')
            if item['anchor'] not in anchors or not all(item.get(k) for k in ['title','question','answer']):
                raise ValueError(f'質問の内容・移動先を確認してください {ident}')
            record=new.get('record','')
            if record and (not record.startswith('https://www.city.sado.niigata.jp/') or int(item.get('page',0))<=0):
                raise ValueError(f'会議録のURLまたはページ番号を確認してください {ident}')
            tags[ident]=item['tags']
            entries.append(dict(item, year=date.year,month=date.month,meeting_key=key,
                question_date=f'{date.year}年{date.month}月{date.day}日',
                youtube=video,source_type='record' if record else 'report',
                evidence=record+'#page='+str(item['page']) if record else '',
                report_url=meeting['url']+'#'+item['anchor']))
    valid={c['id'] for c in categories['categories']}
    for ident,values in tags.items():
        if not values or len(values)!=len(set(values)) or not set(values)<=valid:
            raise ValueError(f'質問のカテゴリを確認してください {ident}')
    return entries, categories['categories'], tags


def past_questions_page(index):
    entries, categories, assignments=index
    total=len(entries)
    span=meeting_range([q['meeting_key'] for q in entries])
    by_period={}
    for q in entries:
        by_period.setdefault(q['meeting_key'],[]).append(q)
    # 各例から、そのテーマの一般質問に直接リンクする。
    highlights = [
        ('2026-09-10', '原子力災害で｜島外避難が必要になったら', '原子力防災',
         '柏崎刈羽原発で事故が起きた場合、佐渡では建物の中にとどまる「屋内退避」が基本です。島外避難が必要になったとき、どの港を使い、船を降りた後はどう移動するのかを尋ねました。',
         '市は、原子力災害に備えた島外避難の計画はなく、経路も検討していないと答えました。使う港は風向きなどに応じて国や県と協議して決めるとのことです。',
         '新潟西港が使えない場合に備え、佐渡汽船の船を新潟東港に着けて乗客を降ろせるか、事前に調べてはどうかと提案しました。市は、国や県、関係する自治体との調整が必要だと答えました。'),
        ('2024-09-10', '高額療養費の通知に｜郵送での申請方法を明記', '国民健康保険',
         '高額療養費の払い戻しは郵送でも申請できます。ところが、市の通知には「手続においでください」とあり、窓口に行かなければならないように読めました。',
         '市に相談した方は「県の統一様式なので変更できない」と説明を受けていました。そこで、新潟市や村上市が郵送での申請を案内している例を示し、見直しを求めました。',
         '市は、改めて確認した結果、市町村ごとに様式を変えられると答えました。その後、市の通知に郵送と窓口それぞれの申請方法と必要書類が明記されました。'),
        # 放水時の水圧と時間は2024年12月12日の本会議録145、149頁。
        # 地域からの声に関する全員協議会の説明は同月11日の村川の質問（78頁）、消防の答弁は80〜81、92〜93頁。
        ('2024-12-10', '消防ポンプの起動遅れ、｜なぜ報告されなかったのか', '消防',
         '11月13日に両津の春日で起きた火災では、最初に到着した消防車のポンプがすぐに動かず、放水の勢いが弱い状態が約2分続きました。',
         '消火活動の後、現場の隊から上司への報告はなく、消防長もポンプの起動が遅れたことを知りませんでした。議会への説明によると、地域の方から声が寄せられ、消防が改めて調べたことで起動の遅れが分かりました。',
         'なぜ起動が遅れ、報告もなかったのかを尋ねました。消防によると、隊員はスイッチを押したつもりでしたが、ポンプが動いたかどうかの確認が不十分でした。現場の隊員たちは、消火活動を終えた後に、ポンプの起動が遅れた原因や再発防止策について話し合うつもりでした。ただ、操作をやり直すとすぐにポンプが動いたため、上司に報告する必要はないと判断したとのことです。',
         '消防はすでに操作手順を見直し、基本操作の訓練を行いました。今後は小さな異常でもすぐに上司に報告するよう徹底すると答えました。'),
        ('2026-09-02', '水道料金の基準は同じ。｜水質の地域差はどうなる？', '水道',
         '水道料金は同じ基準で計算されますが、水に含まれるカルシウムなどの量を示す「硬度」は地域によって違います。真野地域では、ボイラーの故障に悩む声もあります。',
         '浄水場の再編で佐和田地域の水の硬度は下がるのか。再編の対象に入らない真野地域などでは、硬度を下げる軟水器の購入費を補助できないかと尋ねました。',
         '市は、佐和田の水源はまだ決まっておらず、国の水質基準を満たす地域でさらに水質を改善する計画はないと答えました。軟水器などの購入補助も検討していないとのことです。',
         '地域間の公平性と国が示す「おいしい水」の目安を踏まえ、真野地域などの水質をどう改善できるか、引き続き検討していきます。'),
        ('2025-09-08', '夷保育園の送迎に｜旧両津病院の駐車場を', '子育て',
         '夷保育園では、保護者に送迎時の路上駐車を控えるよう呼びかけていました。では、どこに車を止めればよいのか。2024年6月に尋ねたところ、市は具体的な場所を案内できていないと答えました。',
         '園の敷地内にある空きスペースは、園児が玄関まで歩く通り道で、駐車は危ないと市は説明しました。そこで、両津病院の移転を受け、旧病院の駐車場を送迎に使えないかと提案しました。',
         '市は、病院側に確認が取れたので、送迎にも駐車場を使えることを保護者に案内すると答えました。'),
        ('2025-12-08', '公民館の審議会、｜なぜ委員が2年続けて0人？', '社会教育',
         '佐渡市には公民館の運営について話し合った記録があるのに、新潟県の資料では、公民館運営審議会の委員数が2年続けて0人になっていました。なぜ0人なのか、教育委員会に尋ねました。',
         '教育委員会によると、2023年度は社会教育委員が審議会の委員を兼ねていませんでした。公民館の運営は社会教育委員の会議で話し合ったため、審議会の委員数は0人と報告しました。',
         '2024年度は、市の報告に誤りがありました。教育委員会は、県に訂正を依頼し、資料の委員数はすでに正しい人数の10人に直されたと答えました。'),
    ]
    feat=[]
    for item_id,short_title,overline,*paragraphs in highlights:
        q=next((q for q in entries if q['id']==item_id),None)
        if not q:
            raise ValueError(f'一般質問が見つかりません: {item_id}')
        title=''.join(f'<span>{h(phrase)}</span>' for phrase in short_title.split('｜'))
        body_html=''.join(f'<p>{h(p)}</p>' for p in paragraphs)
        feat.append(f'<a class="past-highlight" href="#past-q-{h(q["id"])}"><span class="past-high-kicker">{h(overline)} · {q["year"]}年{q["month"]}月</span><h3>{title}</h3>{body_html}</a>')
    parts=[]
    for key in sorted(by_period,reverse=True):
        items=by_period[key]
        y,m=map(int,key.split('-'))
        vid=items[0].get('youtube')
        video_html=(f'<a class="past-video-link" href="{h(vid)}" rel="noopener noreferrer" target="_blank">一般質問の動画を見る <span aria-hidden="true">↗</span></a>') if vid else ''
        html_items=[]
        for i,q in enumerate(items,1):
            official=''
            if q.get('evidence'):
                label = f'公式会議録（PDF {q["page"]}ページから）' if q.get('report_url') else '佐渡市議会の会議録を読む'
                official=f'<a href="{h(q["evidence"])}" rel="noopener noreferrer" target="_blank">{h(label)} <span aria-hidden="true">↗</span></a>'
                if q.get('report_url'):
                    official+=f'<a href="{h(path(q["report_url"]))}">{m}月の議会報告を読む <span aria-hidden="true">→</span></a>'
            tags=assignments[q['id']]
            tags_html=''.join(f'<span>{h(next(c["label"] for c in categories if c["id"]==tag))}</span>' for tag in tags)
            video_link=(f'<a href="{h(q["youtube"])}" rel="noopener noreferrer" target="_blank">一般質問の動画を見る <span aria-hidden="true">↗</span></a>' if q.get('youtube') else '')
            extra_terms=f' data-terms="{h(q["terms"])}"' if q.get('terms') else ''
            html_items.append(f'''<details class="past-question" id="past-q-{h(q['id'])}" data-question-id="{h(q['id'])}" data-primary-category="{h(tags[0])}" data-categories="{h(' '.join(tags))}" data-meeting="{h(key)}"{extra_terms}><summary><span class="past-question-field">{i:02d}<span class="past-question-date">{q['year']}年{q['month']}月</span></span><span class="past-question-title">{h(q['title'])}</span><span class="past-detail-arrow" aria-hidden="true">＋</span></summary><div class="past-detail"><div class="past-question-tags" aria-label="関連カテゴリ">{tags_html}</div><dl class="past-qa"><div class="past-qa-entry"><dt>何を質問した？</dt><dd>{h(q['question'])}</dd></div><div class="past-qa-entry"><dt>市の答弁・確認したこと</dt><dd>{h(q['answer'])}</dd></div></dl><div class="past-source-links">{official}{video_link}</div></div></details>''')
        if items[0].get("report_url") and items[0].get("evidence"):
            video_html='<div class="period-evidence"><span class="report-origin">公式会議録に基づく要約</span>'+video_html+'</div>'
        period_label=(f'{y}年{m}月定例会' if key!='2025-02' else '2025年2月定例会 <small class="past-meeting-note">一般質問は3月6日</small>')
        parts.append(f'''<section class="past-period" aria-labelledby="past-period-{key}"><div class="past-period-head" id="past-period-{key}"><div><span class="eyebrow">{y} / {m:02d}</span><h3>{period_label}</h3></div>{video_html}</div><div class="past-question-list" data-month-list="{h(key)}">{''.join(html_items)}</div></section>''')
    category_cards=[f'<button type="button" class="past-category-card is-active" data-category-choice="all" aria-pressed="true"><span class="past-category-icon" aria-hidden="true">▦</span><span class="past-category-name">すべての分野</span><span class="past-category-count">{total}テーマ</span></button>']
    category_groups=[]
    for category in categories:
        cat_id=category['id']
        relevant=sum(cat_id in assignments[q['id']] for q in entries)
        primary_count=sum(assignments[q['id']][0]==cat_id for q in entries)
        category_cards.append(f'<button type="button" class="past-category-card" data-category-choice="{h(cat_id)}" aria-pressed="false"><span class="past-category-name">{h(category["label"])}</span><span class="past-category-count">{relevant}テーマ</span></button>')
        category_groups.append(f'<section class="past-category-group" data-category-group="{h(cat_id)}" aria-labelledby="past-category-heading-{h(cat_id)}"><div class="past-category-group-head"><h3 id="past-category-heading-{h(cat_id)}">{h(category["label"])}</h3><span class="past-category-group-count" data-primary-count="{primary_count}">{primary_count}テーマ</span></div><div class="past-question-list" data-category-list="{h(cat_id)}"></div></section>')
    month_jumps=''
    for year in sorted({s[:4] for s in by_period},reverse=True):
        buttons=''.join(f'<a href="#past-period-{s}" data-to-month="{s}">{int(s[5:])}月</a>' for s in sorted(by_period,reverse=True) if s.startswith(year))
        month_jumps+=f'<div><b>{year}年</b>{buttons}</div>'
    intro=f'<header class="wrap page-top archive-head"><a class="back-council" href="{path("/council/")}">← 議会報告の一覧へ</a><h1 class="page-title" id="past-all-title">一般質問と市の答弁</h1><div class="archive-summary"><span>{span}</span><a href="#past-search">全{total}テーマから探す ↓</a></div></header>'
    body=intro+f'''<div class="wrap past-archive">
    <section class="past-highlights" aria-labelledby="past-highlight-title">
      <div class="profile-section-heading"><h2 id="past-highlight-title">取り上げたテーマの一例</h2></div>
      <div class="past-highlights-grid">{''.join(feat)}</div>
    </section>
    <section class="past-all" aria-labelledby="past-search">
    <div class="profile-section-heading"><h2 id="past-search">一般質問を探す</h2></div>
    <span class="view-start" id="by-category"></span><span class="view-start" id="by-month"></span>
    <div class="question-search" hidden data-question-search>
      <label for="questions-query"><svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="10" cy="10" r="7"></circle><path d="m15 15 6 6"></path></svg></label>
      <input type="search" id="questions-query" aria-label="質問と答弁をキーワードで検索" placeholder="水道、公用車などで検索" autocomplete="off">
      <button type="button" data-reset-query hidden>クリア</button>
    </div>
    <div class="past-view-switch" data-past-switch hidden role="tablist" aria-label="一般質問の探し方">
      <button type="button" class="past-view-tab" id="past-tab-category" data-past-view="category" role="tab" aria-controls="past-panel-category" aria-selected="false" tabindex="-1"><span aria-hidden="true">▦</span> 分野から探す</button>
      <button type="button" class="past-view-tab is-active" id="past-tab-month" data-past-view="month" role="tab" aria-controls="past-panel-month" aria-selected="true" tabindex="0"><span aria-hidden="true">▤</span> 年月から探す</button>
    </div>
    <div id="past-panel-category" data-past-category-panel role="tabpanel" aria-labelledby="past-tab-category" hidden>
       <p class="past-category-guide">複数の分野に関係する質問も、一覧には一度だけ表示します。</p>
       <div class="past-category-grid" aria-label="カテゴリを選ぶ">{''.join(category_cards)}</div>
       <div class="past-category-results" aria-live="polite" aria-atomic="false"><div class="past-category-results-head"><h3 data-category-results-title>分野別の質問</h3><p data-category-results-count>全{total}テーマ</p></div>{''.join(category_groups)}</div>
    </div>
    <div id="past-panel-month" data-past-month-panel role="tabpanel" aria-labelledby="past-tab-month"><p class="past-info-small">定例会ごとに、新しい順で表示しています。</p><div class="month-jumps" aria-label="定例会の選択">{month_jumps}</div><p data-month-count role="status"></p>{''.join(parts)}</div>
    <div class="no-match" hidden data-none-found>該当する質問がありません。<button type="button" data-reset-all>すべての質問を表示</button></div></section>
    <p class="archive-return"><a href="{path("/council/")}">← 議会報告の一覧へ</a></p></div>'''
    return layout(title='一般質問と市の答弁',desc=f'村川たくとの佐渡市議会での一般質問。{span}の全{total}テーマと答弁を分野・年月別に掲載しています。',body=body,current='council',url='/council/past/',extra_head=f'<link rel="stylesheet" href="{path("/assets/council.css")}">')


def council_symbol(name):
    shapes={
        'bousai':'<path d="M3 15 16 4l13 11M6 13v14h20V13"/><path d="M13 27v-7h6v7"/><path d="M16 10v6m-3-3h6" stroke="#bf7218"/>',
        'school':'<path d="M2 27h28M4 26V13h6m12 0h6v13M10 26V9l6-4 6 4v17M14 27v-7h4v7M7 17v1m18-1v1M7 21v1m18-1v1"/><circle cx="16" cy="13" r="3.2" stroke="#bf7218"/><path d="M16 11.6V13l1 .6" stroke-width="1.2"/>',
        'safety':'<path d="m4 16 3.5-8A2 2 0 0 1 9.3 7h13.4a2 2 0 0 1 1.8 1l3.5 8v8H4zM6 15h20m-20 9v3h4v-3m12 0v3h4v-3M3 12h2m22 0h2m-15 8h4"/><path d="M8 19h2m12 0h2" stroke-width="3" stroke="#bf7218"/>',
        'find':'<circle cx="13.5" cy="13.5" r="9.5"/><path d="m20.5 20.5 8 8" stroke-width="2.6"/>',
        'default':'<path d="M4 5h24v17H14l-7 6v-6H4zM10 11h12M10 16h8"/>'
    }
    return f'<svg aria-hidden="true" viewBox="0 0 32 32" width="32" height="32" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{shapes.get(name,shapes["default"])}</svg>'


def council_index(reports,index):
    entries=index[0]
    span=meeting_range([q['meeting_key'] for q in entries])
    directory=path('/council/past/')
    leading=''
    if reports:
        latest=reports[0]
        date=dt.date.fromisoformat(latest['date'])
        cards=[]
        for i, t in enumerate(latest['topics'],1):
            anchor=t.get('anchor') or f'topic-{i}'
            label=t.get('nav_label') or f'質問 {i}'
            title=''.join(f'<span>{h(phrase)}</span>' for phrase in t['title'].split('｜'))
            cards.append(f'''<li class="digest-item"><span class="digest-icon">{council_symbol(anchor)}</span><span class="digest-text"><span class="digest-label">{h(label)}</span><span class="digest-title">{title}</span></span></li>''')
        leading=f'''<section class="digest" aria-labelledby="latest-heading">
          <div class="digest-head"><h2 id="latest-heading">最新の一般質問</h2><time datetime="{date.isoformat()}">{date.year}年{date.month}月{date.day}日</time></div>
          <ul class="digest-list" role="list">{"".join(cards)}</ul>
          <div class="digest-foot"><a href="{h(path(latest['url']))}">{date.month}月の議会報告を読む<span class="digest-more">（委員会を含む）</span><span aria-hidden="true">→</span></a></div>
        </section>'''
    meeting_links={}
    for report in reports:
        year, month=report['slug'].split('-')
        names='・'.join(q.get('nav_label') or q['title'].split('｜')[0] for q in report.get('topics',[]))
        meeting_links.setdefault(year,[]).append(f'''<li><a href="{h(path(report['url']))}"><b>{int(month)}月</b><span>{h(names)}</span><i aria-hidden="true" class="council-chevron"></i></a></li>''')
    summary=''.join(f'<div class="year-set"><h3>{h(year)}年</h3><ul>{"".join(items)}</ul></div>' for year,items in meeting_links.items())
    body=f'''<div class="wrap council-home">
      <header class="council-home-head"><div class="eyebrow">COUNCIL</div><h1>議会で何してる？</h1></header>
      {leading}
      <div class="council-columns">
        <section class="find-questions" aria-labelledby="find-questions-title">
          <h2 id="find-questions-title">これまでの一般質問</h2>
          <p class="council-range">{span}<span>全{len(entries)}テーマ</span></p>
          <a class="archive-link" href="{directory}">{council_symbol('find')}<span>質問と答弁を探す</span><i class="council-chevron" aria-hidden="true"></i></a>
        </section>
        <section class="reports-by-date" id="reports" aria-labelledby="report-calendar-title">
          <h2 id="report-calendar-title">定例会ごとの議会報告</h2>
          <p>一般質問と委員会でのやり取りをまとめました。</p>
          {summary}
        </section>
      </div>
      <aside class="official-records"><a href="https://www.city.sado.niigata.jp/site/gikai/" target="_blank" rel="noopener noreferrer">会議録・議案などの資料は佐渡市議会の公式サイトへ <span aria-hidden="true">↗</span></a></aside>
    </div>'''
    return layout(title='議会で何してる？',desc='佐渡市議会議員・村川たくとの一般質問を分野・年月から探せます。定例会ごとの報告では、一般質問と委員会でのやり取りを紹介します。',body=body,current='council',url='/council/',extra_head=f'<link rel="stylesheet" href="{path("/assets/council.css")}">')


def committee_impression_html(raw, detailed=False):
    """Render committee questions from ONE free-text field; otherwise show raw text safely.

    Blocks follow the simple format:
      01｜title
      背景：context (optional)
      私の確認：question
      市の答弁：answer
      答弁を受けて：follow-up (optional)
    Empty-line-separated blocks can be pasted together into the CMS's 所感 field.
    Other free text falls back to an ordinary pre-line paragraph without loss.
    """
    text = str(raw or '').strip()
    if not text:
        return ''
    blocks = [part.strip() for part in re.split(r'\n\s*\n', text) if part.strip()]
    cards=[]
    notes=[]
    for block in blocks:
        if block.startswith('※'):
            notes.append(block)
            continue
        lines = block.splitlines()
        lead = follow = ''
        if len(lines) > 1 and lines[1].startswith('背景：'):
            lead = f'<p class="committee-lead">{h(lines.pop(1).removeprefix("背景："))}</p>'
        if lines[-1].startswith('答弁を受けて：'):
            follow = f'<div class="committee-qa-label">答弁を受けて</div><p>{h(lines.pop().removeprefix("答弁を受けて："))}</p>'
        if len(lines) != 3:
            return f'<p class="committee-freeform">{h(text)}</p>'
        match = re.fullmatch(r'([0-9]{2})[｜|]\s*(.+)', lines[0].strip())
        if not match or not lines[1].startswith('私の確認：') or not lines[2].startswith('市の答弁：'):
            return f'<p class="committee-freeform">{h(text)}</p>'
        number,title = match.groups()
        question=lines[1].split('：',1)[1].strip()
        answer=lines[2].split('：',1)[1].strip()
        title_html = h(title)
        if detailed and '　' in title:
            name, subtitle = title.split('　', 1)
            title_html = f'{h(name)}<span class="subtitle">{h(subtitle)}</span>'
        cards.append(f'<article class="committee-question-card"><div class="committee-card-head"><span class="committee-number" aria-hidden="true">{h(number)}</span><h4>{title_html}</h4></div>{lead}<div class="committee-qa"><div class="committee-qa-label">私の確認</div><p>{h(question)}</p><div class="committee-qa-label">市の答弁</div><p>{h(answer)}</p>{follow}</div></article>')
    if not cards:
        return f'<p class="committee-freeform">{h(text)}</p>'
    note_html=''.join(f'<p class="committee-context-note">{h(note)}</p>' for note in notes)
    return '<div class="committee-question-grid">'+''.join(cards)+'</div>'+note_html


def report_page(r):
    period = r.get('period') or ''
    detailed = bool(period)
    has_index = detailed or any(t.get('nav_label') for t in r.get('topics',[]))
    toc = []
    used_ids = {'main','committee','sources','main-nav'}
    topics=''
    for number, topic in enumerate(r.get('topics',[]), 1):
        pieces=[]
        # Newspaper-style concise bullet summary, with the original report layout as fallback.
        body=topic.get('body','').strip()
        if body:
            paragraphs=[line.strip() for line in body.splitlines() if line.strip()]
            for line in paragraphs:
                if line.startswith(('・','●','- ')):
                    cleaned=line[1:].strip() if line[0] in '・●' else line[2:].strip()
                    pieces.append(f'<h4>{h(cleaned)}</h4>' if detailed else f'<p class="report-bullet">{h(cleaned)}</p>')
                else:
                    pieces.append(f'<p class="report-copy">{h(line)}</p>')
            if topic.get('impression'):
                pieces.append(f'<div class="impression-box"><div class="label">所感</div><p>{h(topic["impression"])}</p></div>')
        else:
            for label,key,cls in [('質問したこと','question',''),('市の答弁','answer','answer-box'),('所感','impression','impression-box'),('再質問・補足','followup','followup-box'),('現在の状況','status','')]:
                value=topic.get(key,'')
                if value:
                    pieces.append(f'<div class="{cls}"><div class="label">{h(label)}</div><p>{h(value)}</p></div>')
        if pieces:
            title = topic.get('title','議題')
            if has_index:
                anchor = topic.get('anchor') or f'topic-{number}'
                if anchor in used_ids or not re.fullmatch(r'[a-zA-Z0-9-]+',anchor):
                    raise ValueError(f'目次のリンク名が正しくありません：{anchor}')
                used_ids.add(anchor)
                first, _, rest = title.partition('｜')
                tail = f'<span class="phrase">{h(rest)}</span>' if rest else ''
                toc.append(f'<a href="#{anchor}"><small>{number:02}</small>{h(topic.get("nav_label") or first)}</a>')
                topics+=f'<article class="topic" id="{anchor}"><h3 data-n="{number:02}"><span>{h(first)}{tail}</span></h3>{"".join(pieces)}</article>'
            else:
                topics+=f'<article class="topic"><h3>{h(title)}</h3>{"".join(pieces)}</article>'
    extras=''
    committee_items=r.get('committee_items',[])
    if committee_items:
        com_html=''.join(f'<div class="committee-entry"><h3>{h(c.get("name","委員会"))}</h3>{committee_impression_html(c.get("impression",""), detailed)}</div>' for c in committee_items if c.get('name') or c.get('impression'))
        if com_html:
            section_id = ' id="committee"' if has_index else ''
            if has_index:
                toc.append('<a href="#committee">委員会</a>')
            extras+=f'<section{section_id}><h2>委員会で確認したこと</h2>{com_html}</section>'
    elif r.get('committee'):
        extras+=f'<section><h2>委員会で取り上げたこと</h2><p style="white-space:pre-line">{h(r["committee"])}</p></section>'
    if r.get('note'):
        extras+=f'<section><h2>補足</h2><p style="white-space:pre-line">{h(r["note"])}</p></section>'
    links = []
    groups = {}
    for item in r.get('links',[]):
        if not item.get('url','').startswith('https://'):
            continue
        # Keep references to our own reports in the same tab and under the current base path.
        url = item['url']
        dest = urlsplit(url)
        internal = dest.netloc == 'takuto.murakawa.xyz' and dest.path.startswith('/council/')
        if internal:
            url = dest._replace(scheme='', netloc='', path=path(dest.path)).geturl()
        entry = link(item.get('label','関連資料'), url, external=not internal)
        if item.get('group'):
            groups.setdefault(item['group'],[]).append(entry)
        else:
            links.append(f'<li>{entry}</li>')
    if links or groups:
        section_id = ' id="sources"' if detailed else ''
        heading_text = '関連資料・過去の報告' if detailed else '議事録・動画・資料'
        if detailed and report_video_url(r):
            heading_text = '動画・関連資料・過去の報告'
        extras+=f'<section{section_id}><h2>{heading_text}</h2><ul class="source-list">{"".join(links)}</ul>'
        for name, entries in groups.items():
            extras+=f'<div class="references"><h3>{h(name)}</h3><div><span>{h(r["date"][:4])}年</span>{"".join(entries)}</div></div>'
        extras+='</section>'
    if not topics: topics='<div class="empty-state">詳細は確認できたものから掲載します。</div>'
    draft_notice = '<div class="draft-notice" role="status">確認用の下書きです。公開サイトにはまだ掲載していません。</div>' if r.get('preview_only') else ''
    if has_index:
        if not period:
            period = f'開催：{int(r["date"][:4])}年{int(r["date"][5:7])}月'
        intro = f'<nav class="index" aria-label="このページの目次">{"".join(toc)}</nav>'
        stylesheet = '/assets/report-detail.css' if detailed else '/assets/report-index.css'
        styles = f'<link rel="stylesheet" href="{h(path(stylesheet))}">'
    else:
        intro = f'<p class="report-date">開催：{h(str(int(r["date"][:4]))+"年"+str(int(r["date"][5:7]))+"月")}</p>'
        styles = ''
    body=heading('COUNCIL REPORT',r['title'],r.get('summary',''),period)+f'<section class="wrap report-body">{draft_notice}{intro}<h2>一般質問</h2>{topics}{extras}<div class="round-links">{link("← 議会報告の一覧へ",path("/council/"))}</div></section>'
    return layout(title=r['title'],desc=r.get('summary') or r['title'],body=body,current='council',url=r['url'],noindex=r.get('preview_only',False),extra_head=styles)


def games_page():
    body=heading('PLAY & LEARN','遊んで学ぶ','架空の島を育てるシミュレーションゲーム。無料で遊べます。')+f'''<section class="wrap game-list-page"><div class="game-grid">{games_cards()}</div><div class="panel soft"><h2>このゲームについて</h2><p>舞台は架空の島「ミライ島」です。</p><p>遊び方はゲームのスタート画面で確認できます。</p></div></section>'''
    return layout(title='遊んで学ぶ',desc='無料ブラウザゲーム「島おこし！ミライ島」。架空の島づくりを通じて、地域の仕事や暮らし、公共サービスを考えるシミュレーションゲームです。',body=body,current='games',url='/games/')


def contact_page():
    email=h(CONF['email'])
    body=heading('CONTACT','お問い合わせ','活動へのご意見やご連絡はこちらから。')+f'''<section class="wrap"><div class="panel contact-box"><h2>メールで連絡する</h2><p class="contact-mail"><a href="mailto:{email}">{email}</a></p><p>お送りいただいた内容は，確認のうえ必要に応じてお返事します。</p><p class="smallnote">氏名・連絡先など，必要以上の個人情報は書かないようお願いします。</p></div><section class="contact-social" aria-labelledby="contact-social-title"><div class="section-kicker">FOLLOW</div><h2 class="section-title" id="contact-social-title">SNSはこちら</h2>{social_links()}</section></section>'''
    return layout(title='お問い合わせ',desc='佐渡市議会議員・村川拓人（村川たくと）へのお問い合わせと、X・Instagram・Facebookの公式SNSアカウントの案内です。',body=body,current='contact',url='/contact/')


def privacy_page():
    body=heading('PRIVACY','個人情報の取り扱い','このサイトの利用と，お問い合わせについて。')+'''<section class="wrap"><div class="panel report-body"><h2>サイトの閲覧</h2><p>このサイト独自のアクセス解析や広告による閲覧履歴の追跡は行っていません。公開サービス側で通信記録が処理される場合があります。</p><h2>お問い合わせ</h2><p>メール等で受け取った氏名・メールアドレス・相談内容は，返信や相談への対応に必要な範囲で取り扱います。法令上必要な場合などを除き，本人の同意なく別の目的で利用しません。</p><h2>ゲーム</h2><p>「島おこし！ミライ島」はブラウザで動き，ゲームの進行状況を利用中の端末内に保存します。オンラインランキングが提供されている場合，上位30位に入る可能性がある方に限り，希望に応じてニックネームと総合評価を登録できます。登録された名前と点数は公開されます。ランキングへの接続時にはCloudflareが通信情報を処理し，登録時には不正利用防止のためIPアドレスから日単位のハッシュ値を生成します（IPアドレス自体はランキングデータベースに保存しません）。ランキング登録をしなくてもゲームは遊べます。</p><h2>外部サイト</h2><p>SNSや佐渡市議会などの外部サイトへ移動した後は，移動先の規約や個人情報の取り扱いが適用されます。</p></div></section>'''
    return layout(title='個人情報の取り扱い',desc='村川たくと公式サイトの個人情報の取り扱いについて。',body=body,url='/privacy/')


def not_found():
    body=f'<section class="wrap not-found"><div><h1>404</h1><h2>ページが見つかりません</h2><p>アドレスが変わったか，ページが移動した可能性があります。</p>{link("トップへ戻る →",path("/"),"text-link")}</div></section>'
    return layout(title='ページが見つかりません',desc='404',body=body,url='/404.html',noindex=True)


def build():
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT/'assets',OUT/'assets')
    for game in GAMES:
        game_dir = game['url'].strip('/').split('/')[-1]
        shutil.copytree(ROOT/'games'/game_dir, OUT/'games'/game_dir)
    reports=report_data()
    questions=question_index(reports)
    urls=[]
    for url,func in [('/',lambda:home_page(reports)),('/about/',about_page),('/ideas/',ideas_page),('/games/',games_page),('/contact/',contact_page),('/privacy/',privacy_page)]:
        write_page(url,func());urls.append(url)
    write_page('/council/',council_index(reports,questions));urls.append('/council/')
    write_page('/council/past/',past_questions_page(questions));urls.append('/council/past/')
    for report in reports:
        write_page(report['url'],report_page(report));urls.append(report['url'])
    (OUT/'404.html').write_text(not_found(),encoding='utf-8')
    (OUT/'.nojekyll').write_text('',encoding='utf-8')
    if ORIGIN:
        sitemap_urls = [absolute(url) for url in urls] + [absolute(game['url']) for game in GAMES]
        entries = ''.join(f'<url><loc>{xml_escape(url)}</loc></url>' for url in sitemap_urls)
        (OUT / 'sitemap.xml').write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>',
            encoding='utf-8',
        )
        (OUT / 'sitemap.txt').write_text('\n'.join(sitemap_urls) + '\n', encoding='utf-8')
        (OUT / 'robots.txt').write_text(
            'User-agent: *\nAllow: /\n'
            f'Sitemap: {absolute("/sitemap.xml")}\n'
            f'Sitemap: {absolute("/sitemap.txt")}\n',
            encoding='utf-8',
        )
    else:
        # Preview is for local use; don't register a nonexistent URL with crawlers.
        (OUT/'robots.txt').write_text('User-agent: *\nDisallow: /\n',encoding='utf-8')
    print(f'Built {len(urls)} pages, {len(reports)} published reports and {len(GAMES)} games at {OUT}')

if __name__ == '__main__': build()
