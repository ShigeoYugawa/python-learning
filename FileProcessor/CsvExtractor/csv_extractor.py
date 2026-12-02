
"""
実装目的
- CSVファイルを読み込む。
- 年齢（age列）を指定した比較条件に従って抽出する。
- 比較演算子（gt / ge / eq / le / lt / ne）を指定できる。
- 比較する整数値をコマンドライン引数で指定できる。
- 抽出結果を別のCSVファイルに保存する。
- ファイルパスはコマンドライン引数で受け取る。
- 不正な年齢のレコードはスキップする。
- CSVの列数不一致はエラーとする。
- 出力途中のエラーから既存ファイルを保護する。
"""


# --------------------------------------------------
# コマンドラインからの実行例
# --------------------------------------------------

# 30歳以上（30歳を含む）のレコードを抽出
# python csv_extractor.py --input_path input\users.csv --output_path output\filtered.csv --operator ge --value 30

# 30歳より大きいレコードを抽出
# python csv_extractor.py --input_path input\users.csv --output_path output\filtered.csv --operator gt --value 30

# 30歳と一致するレコードを抽出
# python csv_extractor.py --input_path input\users.csv --output_path output\filtered.csv --operator eq --value 30

# 30歳以下のレコードを抽出
# python csv_extractor.py --input_path input\users.csv --output_path output\filtered.csv --operator le --value 30

# 30歳未満のレコードを抽出
# python csv_extractor.py --input_path input\users.csv --output_path output\filtered.csv --operator lt --value 30

# 30歳と一致しないレコードを抽出
# python csv_extractor.py --input_path input\users.csv --output_path output\filtered.csv --operator ne --value 30



import argparse
import csv
import operator
import os
import sys
import tempfile
from contextlib import suppress
from pathlib import Path


# --------------------------------------------------
# 定数
# --------------------------------------------------

OPERATORS = {
    "lt": operator.lt,
    "le": operator.le,
    "eq": operator.eq,
    "ge": operator.ge,
    "gt": operator.gt,
    "ne": operator.ne,
}


# --------------------------------------------------
# コマンドライン引数パーサー
# --------------------------------------------------

class CustomArgumentParser(argparse.ArgumentParser):
    """
    エラー表示をカスタマイズして正常処理表示とデザインを揃える
    使い方：
        parser = CustomArgumentParser()
    """

    def error(self, message: str) -> None:
        self.exit(2, f"[ERROR] {message}\n")


# --------------------------------------------------
# CSV抽出処理
# --------------------------------------------------

def extract_csv(
    input_path: Path,
    output_path: Path,
    operator_type: str,
    value: int
) -> None:

    # ガード句
    # ----------------------------------------------
    
    # 入力ファイルの存在確認
    if not input_path.exists():
        raise FileNotFoundError(
            f"入力ファイルが見つかりません: {input_path}"
    )

    # 入力パスがディレクトリでないことを確認する
    if input_path.is_dir():
        raise IsADirectoryError(
            f"入力パスがディレクトリです: {input_path}"
    )

    # 入力パスが通常ファイルであることを確認
    if not input_path.is_file():
        raise ValueError(
            f"入力パスが通常ファイルではありません: {input_path}"
    )

    # 入力ファイルと出力ファイルが同一でないことを確認する（絶対パスで比較）
    if input_path.resolve() == output_path.resolve():
        raise ValueError(
            "入力ファイルと出力ファイルに同じパスは指定できません。"
    )


    # ファイル操作
    # ----------------------------------------------

    # 演算子のキー（gt / ge / eq など）から対応する比較関数を取得する
    # 動作イメージ: operator_type が "ge" の場合、operator.ge を取得する
    if operator_type not in OPERATORS:
        raise ValueError(
            f"無効な比較演算子です: {operator_type}"
        )

    comparison = OPERATORS[operator_type]

    # 入力CSVファイルを開く
    with input_path.open(
        mode="r",
        encoding="utf-8",
        newline=""
    ) as input_file:

        # CSVの各行に共通して使用する、余分な列の値を取り出すための専用キーを生成する
        extra_fields_key = object()

        # DictReaderでCSVを読み込む
        reader = csv.DictReader(
            input_file,
            restkey=extra_fields_key, # ヘッダーより余分な列を格納するキー
            restval=None,
            strict=True
        )

        # ガード句
        # ----------------------------------------------

        # ヘッダーの存在を確認する
        if not reader.fieldnames:
            raise ValueError(
                f"CSVファイルにヘッダーが存在しません: {input_path}"
            )

        # age列の存在を確認する
        if "age" not in reader.fieldnames:
            raise ValueError(
                f"CSVファイルにage列が存在しません: {input_path}"
            )

        # 出力先ディレクトリを作成する
        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )


        # 書き込み処理
        # ----------------------------------------------

        # 一時ファイルのパスを管理する
        temp_path = None

        try:
            # 出力先と同じディレクトリに一時ファイルを作成する
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=output_path.parent,
                prefix=f".{output_path.name}.",
                suffix=".tmp",
                delete=False
            ) as temp_file:

                temp_path = Path(temp_file.name)

                # DictWriterを作成する
                writer = csv.DictWriter(
                    temp_file,
                    fieldnames=reader.fieldnames
                )

                # ヘッダーを書き込む
                writer.writeheader()

                # CSVレコードを1行ずつ処理する
                for row in reader:

                    # ガード句
                    # ----------------------------------------------

                    # 余分な列が存在する場合はエラー
                    if extra_fields_key in row:
                        raise ValueError(
                            f"CSVの列数がヘッダーと一致しません。"
                            f"行番号: {reader.line_num}"
                        )

                    # 列が不足している場合はエラー
                    missing_fields = [
                        field
                        for field in reader.fieldnames
                        if row[field] is None
                    ]

                    if missing_fields:
                        raise ValueError(
                            f"CSVの列数がヘッダーと一致しません。"
                            f"不足している列: {missing_fields}。"
                            f"行番号: {reader.line_num}"
                        )

                    try:
                        # age列の値を整数に変換する
                        age = int(row["age"].strip())
                    except (ValueError, TypeError):
                        continue

                    # 30歳未満の場合はスキップする
                    if not comparison(age, value):
                        continue


                    # 条件に一致するレコードを書き込む
                    writer.writerow(row)

            # 一時ファイルを正式な出力ファイルに置換する
            os.replace(temp_path, output_path)

            # 一時ファイル管理を終了
            temp_path = None

        finally:
            # エラー発生時に残った一時ファイルを削除する
            if temp_path is not None:
                with suppress(OSError):
                    temp_path.unlink(missing_ok=True)


# --------------------------------------------------
# コマンドライン引数処理
# --------------------------------------------------

def parse_args() -> argparse.Namespace:

    # カスタムパーサーでエラー表示を正常処理表示と揃える
    parser = CustomArgumentParser(
        description=(
            "CSVファイルを読み込み、指定した条件に一致するレコードを抽出して、"
            "別のCSVファイルに保存します。"
        )
    )

    parser.add_argument(
        "--input_path",
        type=Path,
        required=True,
        help="読み込むCSVファイルのパス"
    )

    parser.add_argument(
        "--output_path",
        type=Path,
        required=True,
        help="書き込むCSVファイルのパス"
    )

    parser.add_argument(
        "--operator_type",
        choices=OPERATORS.keys(),
        required=True,
        help=(
            "比較演算子"
            "（lt: 未満 / le: 以下 / eq: 一致 / "
            "ge: 以上 / gt: より大きい / ne: 不一致）"
        )
    )

    parser.add_argument(
        "--value",
        type=int,
        required=True,
        help="比較する整数値"
    )

    return parser.parse_args()


# --------------------------------------------------
# メイン処理
# --------------------------------------------------

def main() -> int:

    args = parse_args()

    try:
        # CSV抽出処理を呼び出す
        extract_csv(
            args.input_path,
            args.output_path,
            args.operator_type,
            args.value
        )

    except (OSError, csv.Error, ValueError) as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        return 1

    print("[SUCCESS] CSVの抽出処理が完了しました。")
    return 0

# --------------------------------------------------
# エントリーポイント
# --------------------------------------------------

if __name__ == "__main__":
    raise SystemExit(main())
