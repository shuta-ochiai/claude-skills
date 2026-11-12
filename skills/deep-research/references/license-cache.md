# 確認済みライセンスの一覧

ベースモデルや規約は調査をまたいで何度も出てくるので、一次情報で読んだ結果をここに貯め、次の調査では読み直しを省く。**載せるのは本文を自分で読んだものだけ**(タグや第三者の説明だけで判断したものは載せない)。

## 使い方

- Step 6 で、候補のベースモデルや規約がこの表にあれば、**確認日から90日以内で、版(バージョン・改訂日・HF の lastModified)が変わっていなければ**、表の判定と根拠 URL をそのまま使ってよい。レポートの確認日には表の確認日を書く。
- 90日を過ぎたもの、版が変わったもの、表に無いものは本文を読み、結果をこの表に追記・更新する(調査の最後に行う)。
- ここにあるのは**ライセンス文書・ベースモデルの判定**だけ。個々の LoRA や派生重みは作者の表示が別にあるので、毎回確認する。
- 判定は事実の整理であり、法的助言ではない。

## ベースモデル・モデルライセンス

| 対象 | 判定 | 出力の学習利用 | 要点 | 根拠 | 確認日 |
|---|---|---|---|---|---|
| FLUX.1 [dev] Non-Commercial License v1.1.1(FLUX.1 dev / Fill dev / Kontext dev) | 商用不可 | ✕ 禁止規定あり | 収益を生む活動、エンドユーザーとやり取りする用途を非商用目的から除外。出力で競合モデルを学習することを禁止し、商用目的の学習・蒸留も非商用目的の外。生成画像そのものの商用利用は可 | https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev | 2026-10-05 |
| BFL Self-Hosted Commercial License Terms + Developer Terms of Service(改訂 2026-08-04) | 有償で商用可 | ✕ 禁止規定あり | 商用ライセンスに開発者規約が組み込まれる。BFL と競合する製品・技術の開発に出力を使うことを禁じ、例として出力で他のAIモデルを学習することを挙げる。「競合」の範囲は文言から確定できない | https://bfl.ai/legal/self-hosted-commercial-license-terms 、 https://bfl.ai/legal/developer-terms-of-service | 2026-10-05 |
| FLUX.2-klein-base-4B | 商用可(Apache-2.0) | ✓ 規定なし | モデルカードが「記載はライセンスを制限・変更しない」と明記 | https://huggingface.co/black-forest-labs/FLUX.2-klein-base-4B | 2026-10-05 |
| FLUX.2-klein-9B / -base-9B | 商用不可(FLUX Non-Commercial) | ✕ 非商用の範囲外 | 4B と 9B でライセンスが違う | https://huggingface.co/black-forest-labs/FLUX.2-klein-base-9B | 2026-10-05 |
| Qwen-Image / Qwen-Image-2512 / Qwen-Image-Edit-2509 | 商用可(Apache-2.0) | ✓ 規定なし | | https://huggingface.co/Qwen/Qwen-Image 、 https://huggingface.co/Qwen/Qwen-Image-Edit-2509 | 2026-10-05 |
| Qwen-Image-2.1(Qwen Research License) | 商用不可 | ✕ 非商用の範囲外 | 研究・評価目的に限る。Qwen は版で扱いが変わる | https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE | 2026-10-05 |
| Tongyi-MAI/Z-Image-Turbo | 商用可(Apache-2.0) | ✓ 規定なし | 6B、8 NFE | https://huggingface.co/Tongyi-MAI/Z-Image-Turbo | 2026-10-05 |
| Krea 2(Raw / Turbo)Community License + Acceptable Use Policy | 条件付き | ✓ 規定なし | 関連会社を含む年商100万USD未満なら商用可(§2.3)。それ以上は Enterprise License | https://huggingface.co/Comfy-Org/Krea-2/blob/main/LICENSE.pdf 、 https://krea.ai/krea-2-use-policy | 2026-10-05 |
| Tencent HunyuanWorld-1.0 / HY-World 2.0 Community License | 条件付き | ✕ 禁止(§5(b)) | EU・英国・韓国を Territory から除外。MAU 100万超は別許諾。出力や結果を他のAIの改善に使うことを禁じ、出力の合成データで学習したモデルも Model Derivative とする | https://github.com/Tencent-Hunyuan/HunyuanWorld-1.0/blob/main/LICENSE 、 https://github.com/Tencent-Hunyuan/HY-World-2.0/blob/main/License.txt | 2026-10-05 |
| CreativeML OpenRAIL-M(SD1.x) | 条件付き | △ 派生物扱い | 用途制限の遵守と下流への伝播。出力の合成データで学習した類似モデルを派生物と定義 | https://huggingface.co/spaces/CompVis/stable-diffusion-license/blob/main/license.txt | 2026-10-05 |
| CreativeML Open RAIL++-M(SD2.x、2022年版) | 条件付き | △ 派生物扱い | 定義は OpenRAIL-M と同じ型。stabilityai の SD2.x 公式リポジトリは認証なしで取得できず(API 401)、本文は Internet Archive の写しで確認。重みはコミュニティのミラー頼み | https://web.archive.org/web/2024/https://huggingface.co/stabilityai/stable-diffusion-2/raw/main/LICENSE-MODEL | 2026-10-05 |
| CreativeML Open RAIL++-M(2023-07-26、SDXL) | 条件付き | △ 派生物扱い | 同上 | https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md | 2026-10-05 |
| BAAI NOVA(nova-d48w1024-sdxl1024) | 商用可(Apache-2.0) | ✓ 規定なし | | https://huggingface.co/BAAI/nova-d48w1024-sdxl1024 | 2026-10-05 |
| NVIDIA Open Model License(2025-10-24 版。Cosmos 系、GEN3C、Lyra 1) | 商用可 | ✓ 可(表示義務) | 「Models are commercially usable」と明記。出力は派生物でない。Cosmos やその出力で AI モデルを学習・改善したら「Built on NVIDIA Cosmos」を表示。同等のものなしに安全ガードを外すと権利が自動終了。NVIDIA の更新に従う義務。組み込みの Trustworthy AI 規約は違法用途だけを禁止 | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/ 、 https://www.nvidia.com/en-us/agreements/trustworthy-ai/terms/ | 2026-10-06 |
| Tencent HunyuanWorld-Voyager / HunyuanWorld-Mirror Community License | 条件付き | ✕ 禁止(§5(b)) | 1.0・2.0 と同じ型。EU・英国・韓国を Territory から除外し、出力や結果で他のAIを改善することを禁止 | https://github.com/Tencent-Hunyuan/HunyuanWorld-Voyager/blob/main/LICENSE 、 https://github.com/Tencent-Hunyuan/HunyuanWorld-Mirror | 2026-10-06 |
| The CogVideoX License(CogVideoX-5B / -5B-I2V / 1.5) | 条件付き | ✓ 規定なし | 商用は登録して基本商用ライセンスを取得、月100万訪問まで。軍事・違法目的などを禁止。生成物の権利は利用者。2B は Apache-2.0 で別 | https://huggingface.co/THUDM/CogVideoX-5b/blob/main/LICENSE | 2026-10-06 |
| Stability AI Community License(SVD img2vid-xt ほか) | 条件付き | △ 派生物扱い | 商用は登録制で、年商100万USD超は Enterprise。出力は利用者のもの。モデルの出力をもとに作ったモデルも Derivative Work と定義 | https://huggingface.co/stabilityai/stable-video-diffusion-img2vid-xt/blob/main/LICENSE.md | 2026-10-06 |
| World Labs Terms of Service(Marble、2026-01-21 改訂) | 条件付き(有料・API) | ✕ 禁止規定あり | 有料アカウントと API は出力の権利が利用者にあり商用可。無料アカウントの出力は個人の非商用に限る。競合する製品・AIモデルの開発や、中核機能を複製するシステムの開発にサービスを使うことを禁止 | https://www.worldlabs.ai/terms-of-service | 2026-10-06 |
| Apple Machine Learning Research Model License(apple/Sharp ほか) | 商用不可 | ✕ 非商用の範囲外 | 「sole purpose of scientific research」と明記した研究専用ライセンス。WorldGen(OSS)の use_sharp などで任意の部品として入ることがある | https://huggingface.co/apple/Sharp | 2026-10-06 |
| DA-2(haodongli/DA-2、360°深度推定) | 商用可(Apache-2.0) | ✓ 規定なし | HF タグと GitHub(EnVision-Research/DA-2)の両方が Apache-2.0 | https://huggingface.co/haodongli/DA-2 | 2026-10-06 |
| 3D 再構成・深度の依存(推論で使われる重み) | VGGT-1B: 商用不可(CC BY-NC 4.0)/ VGGT-1B-Commercial: 同意制(本文未読) / Depth Anything V2 Large・DA3-GIANT: 商用不可(CC BY-NC 4.0)/ V2 Small: 商用可(Apache-2.0)/ MoGe・MoGe-2: 商用可(MIT)/ Marigold depth v1-0: Apache-2.0 タグ | — | 3Dワールド生成の多くが推論でこれらを読み込む。判定の層とは別に「依存」として確認する | https://huggingface.co/facebook/VGGT-1B 、 https://huggingface.co/depth-anything/Depth-Anything-V2-Large 、 https://github.com/microsoft/MoGe | 2026-10-06 |
| NVIDIA Open Model Agreement(Release Date: 2026-04-02。nvidia/c-fast-foundationstereo など) | 商用可 | ✓ 規定なし | 「Works are commercially usable」と明記。派生物の作成・配布可、出力の所有権を主張しない。Apache-2.0 に近い構成(再配布時のライセンス同梱・表示)。NVIDIA Open Model License とは別文書 | https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-agreement/ | 2026-10-09 |
| NVIDIA Isaac Sim Additional Software and Materials License(Last Modified: 2025-06-09) | 条件付き | ✓ 規定なし | Isaac Sim 本体(GitHub)は Apache-2.0 だが、Omniverse Kit などの追加部品はこの規約。NVIDIA GPU を載せたシステムでの使用に限り、再配布・第三者提供は不可。社員・委託先による組織内での利用は可 | https://www.nvidia.com/en-us/agreements/enterprise-software/isaac-sim-additional-software-and-materials-license/ | 2026-10-09 |

## コードのライセンス(型)

| 対象 | 判定 | 出力の学習利用 | 要点 | 根拠 | 確認日 |
|---|---|---|---|---|---|
| S-Lab License 1.0(NTU S-Lab の多くのリポジトリ) | 商用不可 | ✕ 非商用の範囲外 | 非商用目的の再配布・利用だけを許し、商用は要問い合わせ | 例: https://github.com/FrozenBurning/Text2Light/blob/master/LICENSE | 2026-10-05 |
| CC BY-NC 4.0(コードに付けられている場合) | 商用不可 | ✕ 非商用の範囲外 | 学習不要の手法でもコード自体が非商用 | 例: https://github.com/orhir/SpheRoPE/blob/main/LICENSE | 2026-10-05 |
| DUSt3R / MASt3R(NAVER) | 商用不可(CC BY-NC-SA 4.0) | ✕ 非商用の範囲外 | 点群の初期化や再構成に多くの動画系手法が使う | https://github.com/naver/dust3r/blob/main/LICENSE | 2026-10-06 |
| Gaussian-Splatting License(Inria・MPII。diff-gaussian-rasterization とその fork) | 商用不可 | ✕ 非商用の範囲外 | 「non-commercially」に限り、商用目的の利用・配布を禁止。3DGS を描画・最適化する手法の多くがこれを入れる。代替は gsplat(Apache-2.0) | https://github.com/rmurai0610/diff-gaussian-rasterization-w-pose/blob/main/LICENSE.md(同じ本文) | 2026-10-06 |
| Nvidia Source Code License (1-Way Commercial)(nvdiffrast) | 商用不可 | ✕ 非商用の範囲外 | 研究・評価目的に限り、商用は NVIDIA だけ | https://github.com/NVlabs/nvdiffrast/blob/main/LICENSE.txt | 2026-10-06 |
| ルートは MIT / Apache だが Inria 派生を同梱する型(Taming 3DGS、FastGS、Mini-Splatting2、Laplacian-GS、ABCD) | 条件付き | ✕ 非商用の範囲外(Inria 部分) | ルートの LICENSE は著者の追加分だけに及ぶ。3DGS 原典由来のファイルは「free for non-commercial, research and evaluation use」の著作権ヘッダを残し、submodule の diff-gaussian-rasterization(中核の CUDA カーネル)は Gaussian-Splatting License のまま。参照できるのはヘッダの無い追加ファイルだけ。FastGS は README で 3DGS・Taming・Speedy-Splat のライセンス順守も求める | https://github.com/fastgs/FastGS 、 https://github.com/humansensinglab/taming-3dgs | 2026-10-08 |
| 非商用の学術研究・個人利用に限る独自ライセンス(CompVis/EDGS、MachinePerceptionLab/ShorterSplatting が同じ文面) | 商用不可 | ✕ 非商用の範囲外 | 「permitted for non-commercial academic research and/or non-commercial personal use only」 | https://github.com/CompVis/EDGS/blob/main/LICENSE.txt | 2026-10-08 |
| PolyForm Noncommercial License 1.0.0(Voxelio iOS デモなど) | 商用不可(別途の書面ライセンスで商用可) | ✕ 非商用の範囲外 | 商用は別の書面ライセンスが必要と COMMERCIAL_LICENSING.md に明記 | https://github.com/Voxelio-app/ios-gaussian-splatting-demo | 2026-10-08 |
| NVIDIA Source Code License / NVIDIA License §3.3(NVlabs の FoundationPose・FoundationStereo・Contact-GraspNet・GraspGen とその HF 重み) | 商用不可 | ✕ 非商用の範囲外 | 「research or evaluation purposes only」(FoundationStereo は research のみ)。派生物にも §3.3 が及ぶ。FoundationPose は HF の nvidia/foundationpose(NVIDIA Open Model License、商用可)、FoundationStereo は nvidia/c-fast-foundationstereo(Open Model Agreement)が商用経路 | https://github.com/NVlabs/FoundationPose/blob/main/LICENSE 、 https://github.com/NVlabs/contact_graspnet/blob/main/License.pdf | 2026-10-09 |
| GraspNet(上海交通大 MVIG)の非商用研究ライセンス + graspnet.net の包括表記(graspnet-baseline、graspness 実装、AnyGrasp SDK、SuctionNet) | 商用不可 | ✕ 非商用の範囲外 | 許諾先は学術機関・非営利団体・個人で、非商用の内部研究に限る。改変物も Software に含む。graspnet.net は「データ・ラベル・コード・モデル」すべてを CC BY-NC-SA とし、商用は要問い合わせ。EconomicGrasp(ルート MIT)は同一コードを含む | https://github.com/graspnet/graspnet-baseline/blob/main/LICENSE 、 https://graspnet.net/about.html | 2026-10-09 |
| ImprovedGS Non-Commercial Research License(浙江大、2026。XiaoBin2001/Improved-GS) | 商用不可 | ✕ 非商用の範囲外 | 非商用の研究・教育・評価に限る。submodule の diff-gaussian-rasterization も本ライセンス。「papers」は対象外と明記し、論文からの独自実装は妨げない。特許条項なし | https://github.com/XiaoBin2001/Improved-GS | 2026-10-14 |
| DashGaussian(YouyuChen0207/DashGaussian) | 商用不可(CC BY-NC 4.0、README のバッジは BY-NC-SA で不一致) | ✕ 非商用の範囲外 | Inria 3DGS に組み込む実装 | https://github.com/YouyuChen0207/DashGaussian | 2026-10-14 |
| ルート MIT だが Inria ヘッダのファイルを含む型の追加分(SAD-GS、Laplacian-GS、AdamW-GS の MCMC 版、Analytic-Splatting) | 条件付き | ✕ 非商用の範囲外(Inria 部分) | SAD-GS・3DGSMCMC_AdamWGS は LICENSE_ORIGINAL.md / LICENSE.md に Inria 本文、Laplacian-GS は gaussian_renderer/ に Inria の非商用ヘッダ、Analytic-Splatting は同梱 rasterizer が Inria | https://github.com/LinjieLyu/SADGS 、 https://github.com/sorenzhang574/Laplacian-GS | 2026-10-14 |
| Apple Sample Code License(apple/ml-perceptual-3dgs) | 商用可(個人・非独占、改変・再配布可、特許は許諾外) | ✓ 規定なし | ただし当該リポジトリはプロジェクトページのみでコードなし。README は 3DGS のライセンス遵守を求める | https://github.com/apple/ml-perceptual-3dgs | 2026-10-14 |
| UC Regents の教育・研究・非営利ライセンス(Dex-Net、GQ-CNN) | 商用不可 | ✕ 非商用の範囲外 | 商用は UC Berkeley OTL に問い合わせ | https://github.com/BerkeleyAutomation/gqcnn/blob/master/LICENSE | 2026-10-09 |
| 浙江大学 3DV(State Key Lab of CAD&CG)の独自表記(zju3dv/PGSR、それを流用した TopoSurfel) | 商用不可 | ✕ 非商用の範囲外 | 「educational, research and non-profit purposes only」。改変物も open-source かつ商用禁止。商用は要問い合わせ | https://github.com/zju3dv/PGSR/blob/main/LICENSE.md | 2026-10-14 |
| NVIDIA Source Code License for SVRaster(NVlabs/svraster、GeoSVR) | 商用不可 | ✕ 非商用の範囲外 | 派生物も含め「non-commercially」= research or evaluation purposes only。Inria の 3DGS ファイルも同梱 | https://github.com/NVlabs/svraster/blob/main/LICENSE | 2026-10-14 |
| GS の表面再構成の公式実装(2DGS・SuGaR・GOF・RaDe-GS・MILo・SOF・CoMe・AGS-Mesh・VCR-GauS・GSDF) | 商用不可 | ✕ 非商用の範囲外 | LICENSE.md が Gaussian-Splatting License のまま。商用で参照できる代替は gsplat の 2DGS(Apache-2.0)、DN-Splatter(Apache-2.0)、gaustudio の抽出スクリプト(MIT、同梱ラスタライザは別) | https://github.com/hbb1/2d-gaussian-splatting/blob/main/LICENSE.md | 2026-10-14 |
| Magic Leap の研究ライセンス(SuperPointPretrainedNetwork・SuperGluePretrainedNetwork) | 商用不可 | ✕ 非商用の範囲外 | 「ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY」。派生物も Magic Leap の所有。LightGlue の SuperPoint 版重み・LoFTR の OT 版も実質この制約を受ける。代替は XFeat(Apache-2.0)・ALIKED(BSD-3)・DISK(Apache-2.0) | https://github.com/magicleap/SuperPointPretrainedNetwork/blob/master/LICENSE | 2026-10-16 |
| DBoW2 の LICENSE.txt(BSD 系の改変) | 条件付き | ✓ 規定なし | BSD 3 条項に「再配布時は原作者へ通知」(第 3 項)を加えた文面。FBoW は README に MIT と書くが LICENSE ファイルなし。ORB-SLAM 同梱の語彙ファイルは GPL の配布物 | https://github.com/dorian3d/DBoW2/blob/master/LICENSE.txt | 2026-10-16 |
| Berton らの VPR 群(CosPlace・EigenPlaces・MegaLoc)と XFeat の重み | 商用可 | ✓ 規定なし | CosPlace・EigenPlaces・MegaLoc は MIT(重みは torch.hub / HF)。MegaLoc の背骨 DINOv2 は Apache-2.0。XFeat はコードと weights/ 同梱の重みが Apache-2.0。MixVPR・pytorch-NetVlad は LICENSE なし(不明)、SALAD は GPL-3.0。MegaLoc の megaloc_model.py の FeatureAggregator は、コメント以外の 67 行中 34 行が SALAD の salad.py と一致する(初版は「Much of the code in this file is from SALAD」。Issue #12 で作者は全面的に書き直して何も共有していないと回答し、該当のコメントを削除)。作者の回答を根拠に MIT として扱う(ユーザー判断、2026-11-10。一致の件は把握済み)。重みは HF の gberton/MegaLoc に MIT の LICENSE(2026-07-28 追加) | https://github.com/gmberton/MegaLoc 、 https://github.com/verlab/accelerated_features | 2026-11-10 |
| hku-mars の LIVO 群(R3LIVE・FAST-LIVO2) | R3LIVE: 商用不可 / FAST-LIVO2: 条件付き(GPL-2.0) | ✕ / ✓ 規定なし | R3LIVE は GPL-2.0 に加え README が「個人・学術利用のみ無料、商用は要相談」。FAST-LIVO2 は GPL-2.0 で商用は作者に相談。GS-LIVO(HKUST-Aerial-Robotics)も src/gs-livo が GPL-2.0 | https://github.com/hku-mars/r3live 、 https://github.com/hku-mars/FAST-LIVO2 | 2026-10-21 |
| LVI-SAM(TixiaoShan/LVI-SAM) | 条件付き(GPL 由来部) | ✓ 規定なし | ルート LICENSE は BSD-3 だが README が VIO 部を VINS-Mono(GPL-3.0)から改変と明記 | https://github.com/TixiaoShan/LVI-SAM | 2026-10-21 |
| SplaTAM(spla-tam/SplaTAM) | 条件付き | ✓ 規定なし | 本体 BSD-3 だが requirements が diff-gaussian-rasterization-w-depth(Inria 系、非商用)。本体のコード・手法は使え、描画は差し替え | https://github.com/spla-tam/SplaTAM | 2026-10-21 |
| Prompt Depth Anything(DepthAnything/PromptDA と HF の -hf 重み) | ViT-S: 商用可 / ViT-L: 商用不可 | ✓ / ✕ | コードと HF タグは Apache-2.0。ViT-L は Depth Anything V2 Large(CC BY-NC 4.0)で初期化と論文に明記、ViT-S のベース DA2-Small は Apache-2.0 | https://github.com/DepthAnything/PromptDA 、 https://huggingface.co/depth-anything/prompt-depth-anything-vits-hf | 2026-10-21 |
| BAD SLAM・OKVIS2-X・Kimera-VIO | 商用可(BSD-3 / BSD-3 / BSD-2) | ✓ 規定なし | BAD SLAM は同梱・外部部品(DLib・g2o・OpenGV)のライセンスにも注意と README | https://github.com/ETH3D/badslam 、 https://github.com/ethz-mrl/OKVIS2-X 、 https://github.com/MIT-SPARK/Kimera-VIO | 2026-10-21 |
| ARKitScenes(apple/ARKitScenes の LICENSE) | 条件付き | — | Apple ソフトウェアを非商用で許諾、加えて月間 7 億 MAU 未満の利用者に商用条項。データ自体の規約は別途要確認 | https://github.com/apple/ARKitScenes/blob/main/LICENSE | 2026-10-21 |

## 学習データ(判定外。自社で再学習するときに自社を拘束する)

| 対象 | 要点 | 根拠 | 確認日 |
|---|---|---|---|
| Matterport3D | 非商用の学術利用に限り、学習済みモデルを派生物に含めて非学術目的の利用・配布を禁止 | https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf | 2026-10-05 |
| Structured3D | 非商用の研究・教育目的に限る | https://structured3d-dataset.org/ | 2026-10-05 |
| Laval Indoor HDR | 学術向けは商用不可。営利組織向けライセンスで学習と出力の第三者提供が可能(要問い合わせ) | http://indoor.hdrdb.com/ | 2026-10-05 |
| Poly Haven | CC0 | https://polyhaven.com/license | 2026-10-05 |
| GraspNet-1Billion / SuctionNet-1Billion | CC BY-NC-SA 4.0(graspnet.net の包括表記)。商用は要問い合わせ | https://graspnet.net/about.html | 2026-10-09 |
| XYZ-IBD / ITODD-MV(BOP-Industrial) | CC BY-NC-SA 4.0(HF の bop-benchmark)。XYZ-IBD の評価コードは GPL-3.0 | https://huggingface.co/datasets/bop-benchmark/xyzibd | 2026-10-09 |
| IPD(BOP-Industrial) | HF は CC BY 4.0、GitHub(intrinsic-ai/ipd)は CC BY-NC-ND 4.0 で食い違う。要確認 | https://huggingface.co/datasets/bop-benchmark/ipd 、 https://github.com/intrinsic-ai/ipd | 2026-10-09 |
| ROBI(反射金属部品のバラ積み。Chrome Screw・Eye Bolt を含む) | CC BY-NC-SA 4.0(配布ページの LICENSE 節) | https://www.trailab.utias.utoronto.ca/robi | 2026-10-09 |

## 手法の特許・3D 認識ライブラリ

| 対象 | 判定 | 要点 | 根拠 | 確認日 |
|---|---|---|---|---|
| Drost らの PPF(点ペア特徴 + 一般化ハフ変換)の特許、MVTec | OSS 実装は条件付き(特許) | opencv_contrib/modules/surface_matching/PATENTS.txt が EP2385483・US8830229 を明記し、OpenCV のライセンスは特許を許諾しないと注記。JP5677798B2 は満了 2030-10-15、US は 2032-06-20、EP は 2030-05-07(いずれも Google Patents の推定)。PCL 等の注記のない実装も方式が同じなら同じ | https://github.com/opencv/opencv_contrib/blob/4.x/modules/surface_matching/PATENTS.txt 、 https://patents.google.com/patent/JP5677798B2/en | 2026-10-27 |
| Open3D / PCL / TEASER++ / small_gicp / MAC / KISS-Matcher | 商用可 | Open3D は MIT(3rdparty に別ライセンス多数)、PCL は BSD、他は MIT | https://github.com/isl-org/Open3D 、 https://github.com/PointCloudLibrary/pcl | 2026-10-27 |
| meiqua/shape_based_matching(LINE-2D) | 商用可(BSD-2-Clause) | README で LINEMOD と同じ方式と説明。LINEMOD 系の特許は未確認 | https://github.com/meiqua/shape_based_matching | 2026-10-27 |
| FreeZe / FreeZeV2 | 不明(コード非公開) | andreacaraffa/freeze はウェブサイトのソースのみ | https://github.com/andreacaraffa/freeze | 2026-10-27 |
| LGPL-2.1 + Open CASCADE exception 1.0(OCCT 8.0.1。OCCTSwift・Mayo・cascadio・occt-import-js など OCCT を中核に使う実装) | 条件付き | — | 例外が許すのは「ヘッダ由来の素材を取り込んだオブジェクトコードを任意の条件で配布すること」だけ(サポート文書に OCCT 使用の明示が条件)。本体を静的リンクする場合は LGPL-2.1 §6 の再リンク可能なオブジェクト提供が残る。別途 Open Cascade の商用ライセンスあり(価格非公開) | https://raw.githubusercontent.com/Open-Cascade-SAS/OCCT/master/OCCT_LGPL_EXCEPTION.txt 、 https://github.com/Open-Cascade-SAS/OCCT | 2026-11-03 |
| STEP 取り込みの OCCT 非依存実装(truck・monstertruck・cadmpeg・arris・foxtrot) | 商用可 | — | truck / monstertruck / cadmpeg は Apache-2.0、arris / foxtrot は MIT か Apache-2.0 の選択制。STEPcode は BSD-3-Clause(パーサのみ)。推移的な crate 依存は未監査 | https://github.com/ricosjp/truck 、 https://github.com/cadmpeg/cadmpeg | 2026-11-03 |
| 局所特徴・マッチングの追加分(LoMa・RaCo・EdgePoint2・DaD・EDM・SupeRANSAC・PoseLib・MAGSAC/GC-RANSAC) | 商用可 | ✓ 規定なし | LoMa はコード MIT(マッチャーは LightGlue 由来で Apache-2.0)、重みは davnords/storage(MIT)のリリース。同じリリースに説明のない commercial_loma_*.pt が 2026-09-26 に追加されている(通常版の学習データに非商用のものが含まれる可能性。商用は commercial_ 版を選び作者に確認)。RaCo は Apache-2.0(重みはリリース)、EdgePoint2 は MIT で重み 14 種を同梱、DaD・SupeRANSAC は MIT、EDM は Apache-2.0、PoseLib は BSD-3、MAGSAC/GC-RANSAC は new BSD(依存は別) | https://github.com/davnords/LoMa 、 https://github.com/cvg/RaCo | 2026-11-06 |
| DINOv3 License(2025-08-19 版。FlexGlue・RoMa v2 など DINOv3 を含む重み) | 条件付き | ✓ 規定なし | ロイヤリティなしの使用・再配布・改変を許諾。再配布時はライセンス同梱、輸出管理(ITAR・軍事用途など)の順守、リバースエンジニアリング禁止。HF は gated: manual。FlexGlue は DINOv3 部分以外の重みが MIT | https://github.com/cvg/FlexGlue/blob/main/DINOv3_LICENSE.md | 2026-11-06 |
| Project Registration License v1.0(zju3dv/EfficientLoFTR) | 条件付き | ✓ 規定なし | 研究・教育・個人は登録不要。企業・組織のプロダクト・プロジェクトでの使用は商用・非商用を問わず事前登録(Google Form)で無償許諾 | https://github.com/zju3dv/EfficientLoFTR/blob/main/LICENSE | 2026-11-06 |
| 非商用の局所特徴・VPR・検証(R2D2・MASt3R・Doppelgangers++・RIPE・Pair-VPR・SiftGPU) | 商用不可 | ✕ 非商用の範囲外 | R2D2 は CC BY-NC-SA 3.0、MASt3R と Doppelgangers++ は CC BY-NC-SA 4.0(チェックポイントも学術データの条件)、RIPE は Fraunhofer の学術ライセンス(内部の非商用評価のみ、特許も同様)、Pair-VPR は CSIRO の非商用 BSD-3-Clause-Clear、SiftGPU(UNC)は教育・研究・非営利のみ | https://github.com/naver/mast3r 、 https://github.com/fraunhoferhhi/RIPE 、 https://github.com/csiro-robotics/Pair-VPR | 2026-11-06 |
| OmniGlue・RoMa・ライセンス表記のない VPR/特徴(MixVPR・pytorch-NetVlad・TeTRA-VPR・LiftFeat・UltraMatch・OANet・mlx-swift-MegaLoc) | 不明 | — | OmniGlue はコード Apache-2.0 だが GCS 配布の重みに表記なし(SuperPoint は rpautrat の MIT 再実装)。RoMa はコード MIT・DINOv2 Apache-2.0 だが重みの配布元表記は未確認。他は LICENSE ファイルなし | https://github.com/google-research/omniglue 、 https://github.com/Parskatt/RoMa | 2026-11-06 |
| nv-tlabs/ppisp(PPISP、v1.3.0) | 商用可(Apache-2.0) | — 生成モデルでない | LICENSE は無改変の Apache-2.0(Copyright 2025-2026 NVIDIA)。全ソースのヘッダも SPDX Apache-2.0。重みの配布なし(controller はシーンごとに学習)。依存は PyTorch・NumPy(BSD-3)、matplotlib(PSF)。gsplat の Apache-2.0 とは別リポジトリで、gsplat は pip の依存として参照 | https://github.com/nv-tlabs/ppisp/blob/main/LICENSE | 2026-11-10 |
