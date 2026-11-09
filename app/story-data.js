// Generated from story.json; run scripts/generate-story-audio.py after editing.
export const chapter={
  "id": "travel-alone",
  "version": 2,
  "title": "第一章：一个人的旅行",
  "intro": "假期将近，小雨想独自去杭州旅行两天。先观看母女的分歧，再通过追问了解背后的原因。核心调查约2—3分钟。",
  "note": "本章为教学新编的虚构情境。旁白和追问采用教师提供剧本，不是教材原文；不代表全部中国家庭。",
  "video": "/videos/travel-alone-cartoon.mp4",
  "poster": "/videos/travel-alone-cartoon-poster.png",
  "background": "/app/assets/story-room.png",
  "voices": {
    "mother": "Flo (中文（中国大陆）)",
    "daughter": "Tingting",
    "narrator": "Reed (中文（中国大陆）)",
    "investigator": "Reed (中文（中国大陆）)"
  },
  "rate": 175,
  "characters": {
    "mother": {
      "name": "妈妈",
      "portrait": "/app/assets/vn-mother.png"
    },
    "daughter": {
      "name": "小雨",
      "portrait": "/app/assets/vn-daughter.png"
    }
  },
  "required": [
    "safety",
    "independence"
  ],
  "nodes": {
    "safety": {
      "letter": "A",
      "choice": "妈妈为什么这么担心？",
      "clue": "safety",
      "required": true,
      "requires": [],
      "lines": [
        {
          "id": "safety-question",
          "speaker": "investigator",
          "text": "阿姨，您以前是不是遇到过什么事，所以特别担心她？",
          "source": "用户提供的教学新编追问原句",
          "audio": "/app/audio/story/safety-question-4355dcea7e.wav"
        },
        {
          "id": "safety-answer-1",
          "speaker": "mother",
          "text": "去年她跟同学去外地参加活动，晚上一直联系不上。我特别着急，后来才知道她的手机没电了。从那以后，我就不太放心她出远门。",
          "source": "用户提供的教学新编补充剧情原句",
          "audio": "/app/audio/story/safety-answer-1-95d3a9b8f6.wav"
        }
      ]
    },
    "independence": {
      "letter": "B",
      "choice": "女儿为什么特别想自己去？",
      "clue": "independence",
      "required": true,
      "requires": [],
      "lines": [
        {
          "id": "independence-question",
          "speaker": "investigator",
          "text": "小雨，你为什么这么想一个人旅行？跟朋友一起去不行吗？",
          "source": "用户提供的教学新编追问原句",
          "audio": "/app/audio/story/independence-question-61f5df9914.wav"
        },
        {
          "id": "independence-answer-1",
          "speaker": "daughter",
          "text": "以前出去玩，很多事情都是别人安排好的。我想试试自己做决定，也想知道遇到问题时，我能不能独立处理。",
          "source": "用户提供的教学新编补充剧情原句",
          "audio": "/app/audio/story/independence-answer-1-aede8be9c8.wav"
        }
      ]
    },
    "preparation": {
      "letter": "C",
      "choice": "女儿为旅行做了哪些准备？",
      "clue": "preparation",
      "required": false,
      "requires": [
        "safety",
        "independence"
      ],
      "lines": [
        {
          "id": "preparation-question",
          "speaker": "investigator",
          "text": "你已经开始做旅行计划了吗？现在准备得怎么样？",
          "source": "用户提供的教学新编追问原句",
          "audio": "/app/audio/story/preparation-question-d7909c1c48.wav"
        },
        {
          "id": "preparation-answer-1",
          "speaker": "daughter",
          "text": "我查过高铁的时间，也看了杭州的一些景点。不过，住在哪里还没最后决定。我觉得自己可以慢慢安排好。",
          "source": "用户提供的教学新编补充剧情原句",
          "audio": "/app/audio/story/preparation-answer-1-9ee6c94a80.wav"
        }
      ]
    },
    "conversation": {
      "letter": "D",
      "choice": "母女平时是怎么沟通的？",
      "clue": "conversation",
      "required": false,
      "requires": [
        "safety",
        "independence"
      ],
      "lines": [
        {
          "id": "conversation-question",
          "speaker": "investigator",
          "text": "你们平时遇到不同意见，也会像今天这样吵架吗？",
          "source": "用户提供的教学新编追问原句",
          "audio": "/app/audio/story/conversation-question-12c2cd7228.wav"
        },
        {
          "id": "conversation-answer-1",
          "speaker": "daughter",
          "text": "有时候我还没说完，妈妈就说不行。我一生气，也不想继续解释了。",
          "source": "用户提供的教学新编补充剧情原句",
          "audio": "/app/audio/story/conversation-answer-1-7f45ba1f09.wav"
        },
        {
          "id": "conversation-answer-2",
          "speaker": "mother",
          "text": "我想多问几句，她就觉得我不相信她。我们说着说着，声音就越来越大。",
          "source": "用户提供的教学新编补充剧情原句",
          "audio": "/app/audio/story/conversation-answer-2-0bce8e59c1.wav"
        }
      ]
    }
  },
  "boardSections": [
    {
      "id": "known",
      "title": "已知事实",
      "icon": "⌁",
      "kind": "videoFacts"
    },
    {
      "id": "discovered",
      "title": "新发现的线索",
      "icon": "✦",
      "kind": "clues"
    },
    {
      "id": "questions",
      "title": "待讨论问题",
      "icon": "？",
      "kind": "questions"
    }
  ],
  "clues": {
    "safety": {
      "title": "过去的担忧经历",
      "icon": "♡",
      "text": "去年小雨和同学外出参加活动，手机没电，一度无法联系。妈妈因此对她出远门更加担心。",
      "source": "补充追问A，非视频已经明确呈现的信息"
    },
    "independence": {
      "title": "独立决策的愿望",
      "icon": "↗",
      "text": "小雨以前外出时常由别人安排。她希望自己做决定，并尝试独立处理问题。",
      "source": "补充追问B，非视频已经明确呈现的信息"
    },
    "preparation": {
      "title": "部分准备已完成，但计划仍不完整",
      "icon": "⌁",
      "text": "小雨查过高铁时间，也看过杭州景点，但住宿尚未决定，旅行计划还不完整。",
      "source": "补充追问C，非视频已经明确呈现的信息"
    },
    "conversation": {
      "title": "沟通方式加剧了矛盾",
      "icon": "☏",
      "text": "小雨感到自己没有说完就被否定；妈妈的追问又被理解成不信任。双方生气后提高音量，解释更少。",
      "source": "补充追问D，非视频已经明确呈现的信息"
    }
  },
  "speakers": {
    "mother": "妈妈",
    "daughter": "小雨",
    "investigator": "你 · 家庭调解员",
    "narrator": "旁白"
  },
  "narrations": {
    "before": {
      "id": "narration-before",
      "speaker": "narrator",
      "text": "假期快到了。大学生小雨想一个人去杭州旅行两天。周五晚上，她兴冲冲地把这个想法告诉妈妈。没想到，两个人很快就吵了起来。这场争吵到底是怎么回事？让我们一起看看。",
      "segments": [
        "假期快到了。",
        "大学生小雨想一个人去杭州旅行两天。",
        "周五晚上，她兴冲冲地把这个想法告诉妈妈。",
        "没想到，两个人很快就吵了起来。",
        "这场争吵到底是怎么回事？",
        "让我们一起看看。"
      ],
      "source": "用户提供的教学虚构旁白原句",
      "captions": [
        {
          "start": 0,
          "end": 1.4645804988662132,
          "text": "假期快到了。"
        },
        {
          "start": 1.5445804988662133,
          "end": 5.233197278911565,
          "text": "大学生小雨想一个人去杭州旅行两天。"
        },
        {
          "start": 5.313197278911565,
          "end": 9.321814058956917,
          "text": "周五晚上，她兴冲冲地把这个想法告诉妈妈。"
        },
        {
          "start": 9.401814058956917,
          "end": 12.584172335600908,
          "text": "没想到，两个人很快就吵了起来。"
        },
        {
          "start": 12.664172335600908,
          "end": 15.04077097505669,
          "text": "这场争吵到底是怎么回事？"
        },
        {
          "start": 15.12077097505669,
          "end": 16.895328798185943,
          "text": "让我们一起看看。"
        }
      ],
      "audio": "/app/audio/story/narration-before-b498c18383.wav"
    },
    "after": {
      "id": "narration-after",
      "speaker": "narrator",
      "text": "刚才的争吵让母女俩都很难过。作为调解员，你需要进一步了解她们的想法。你想先和谁聊一聊？",
      "segments": [
        "刚才的争吵让母女俩都很难过。",
        "作为调解员，你需要进一步了解她们的想法。",
        "你想先和谁聊一聊？"
      ],
      "source": "用户提供的教学虚构旁白原句",
      "captions": [
        {
          "start": 0,
          "end": 2.8886167800453513,
          "text": "刚才的争吵让母女俩都很难过。"
        },
        {
          "start": 2.9686167800453513,
          "end": 6.977233560090703,
          "text": "作为调解员，你需要进一步了解她们的想法。"
        },
        {
          "start": 7.057233560090703,
          "end": 9.071564625850339,
          "text": "你想先和谁聊一聊？"
        }
      ],
      "audio": "/app/audio/story/narration-after-5e3c23f5f5.wav"
    }
  },
  "knownFacts": [
    {
      "title": "女儿的愿望",
      "text": "女儿想独自旅行，自己安排生活，培养独立生活的能力。",
      "source": "视频第1、3句"
    },
    {
      "title": "妈妈的顾虑",
      "text": "妈妈担心安全和女儿缺少独自出远门的经验，目前不同意。",
      "source": "视频第2、4、8句"
    },
    {
      "title": "分歧仍在",
      "text": "双方就旅行发生争执，尚未达成一致；妈妈愿意看计划，还没有答应旅行。",
      "source": "视频第6—8句"
    }
  ],
  "discussionQuestions": [
    "怎样兼顾安全和独立？请说明理由。",
    "怎样改善母女表达和倾听的方式？",
    "如果发生在你熟悉的家庭，可能会怎样处理？可能与哪些具体经验有关？"
  ],
  "continuityNotes": [
    "旁白的旅行两天，与视频的住一晚可衔接为两天一夜；杭州补充了视频未指定的目的地。",
    "视频中的先查路线、订住宿是计划；追问C说明已查高铁与景点，但住宿未定，没有改写为已预订。",
    "过去与同学同行，不等于独自出远门；追问A不冲突于妈妈对独自旅行经验不足的判断。",
    "旁白依照指定剧本概括为争吵，原视频的表演较温和，最后愿意看计划不代表已经同意或和解。",
    "旁白设定周五晚上；保留的示意动画仍是原有明亮客厅，未重做视频灯光或争吵表演。互动对白中双方仍未和解。"
  ]
};
