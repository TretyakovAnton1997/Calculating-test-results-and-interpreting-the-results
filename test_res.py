import pandas as pd
import numpy as np
import os

# Список необходимых колонок
REQUIRED_COLUMNS = [
    'HRP PersonId', 'HRP Табельный номер', 'HRP ФИО', 'Номер попытки',
    'Вопрос', 'Тематика', 'Тип вопроса', 'Максимальный балл за ответ',
    'Правильный вариант (да/нет)', 'Вариант выбран пользователем (да/нет)',
    'Набранный балл в попытке', 'Максимальный балл'
]

def load_data(directory):
    """Загрузка CSV-файлов и выбор нужных колонок"""
    all_files = [f for f in os.listdir(directory) if f.endswith('.csv')]
    df_list = []

    for filename in all_files:
        file_path = os.path.join(directory, filename)
        try:
            # Чтение файла
            df = pd.read_csv(file_path, delimiter=';', low_memory=False)

            # Проверяем наличие 'Тематика' и переименовываем при необходимости
            if 'Тематика' not in df.columns:
                thematic_col = [col for col in df.columns if 'тематик' in col.lower()]
                if len(thematic_col) > 0:
                    df['Тематика'] = df[thematic_col[0]]
                else:
                    df['Тематика'] = 'Не указана'

            # Выбираем только нужные колонки
            df_filtered = df[[col for col in REQUIRED_COLUMNS if col in df.columns]]
            df_list.append(df_filtered)

        except Exception as e:
            print(f"Ошибка при чтении файла {filename}: {e}")

    if not df_list:
        raise ValueError("Не найдено подходящих CSV-файлов в указанной директории")

    return pd.concat(df_list, ignore_index=True)


def calculate_scores(df):
    """Рассчитывает набранные баллы за вопросы"""

    # Добавляем столбец для начисленных баллов
    df['points_earned'] = 0.0

    # Группируем по каждому вопросу пользователя
    question_group = df.groupby(['HRP PersonId', 'Номер попытки', 'Вопрос'])

    for name, group in question_group:
        person_id, attempt_number, question = name

        question_mask = (
            (df['HRP PersonId'] == person_id) &
            (df['Номер попытки'] == attempt_number) &
            (df['Вопрос'] == question)
        )

        question_type = group.iloc[0]['Тип вопроса']
        max_point = group.iloc[0]['Максимальный балл за ответ']

        if question_type == 'Единственный выбор':
            correct_answer = group[group['Правильный вариант (да/нет)'] == 'да']
            user_answer = correct_answer[correct_answer['Вариант выбран пользователем (да/нет)'] == 'да']

            if not user_answer.empty:
                df.loc[question_mask, 'points_earned'] = max_point
            else:
                df.loc[question_mask, 'points_earned'] = 0

        elif question_type == 'Множественный выбор':
            correct_answers = group[group['Правильный вариант (да/нет)'] == 'да']
            selected_correct = correct_answers[correct_answers['Вариант выбран пользователем (да/нет)'] == 'да']

            if len(selected_correct) == len(correct_answers):
                df.loc[question_mask, 'points_earned'] = max_point
            else:
                df.loc[question_mask, 'points_earned'] = 0

    return df


def generate_analytics(df):
    """Генерация аналитики по тематикам с разбивкой на категории"""

    analytics_data = []
    analytics_topic_data = []

    grouped = df.groupby(['HRP PersonId', 'HRP Табельный номер', 'HRP ФИО', 'Номер попытки'])

    for name, group in grouped:
        person_id, employee_number, full_name, attempt_number = name

        # Все уникальные вопросы
        unique_questions = group.drop_duplicates(subset=['Вопрос'])

        # Разделение на категории
        category_1_mask = unique_questions['Максимальный балл за ответ'].isin([1, 2])
        category_2_mask = unique_questions['Максимальный балл за ответ'] == 3

        category1_questions = unique_questions[category_1_mask]
        category2_questions = unique_questions[category_2_mask]

        # Подсчёт метрик по категориям
        points_cat1 = category1_questions['points_earned'].sum()
        points_cat2 = category2_questions['points_earned'].sum()

        max_points_cat1 = category1_questions['Максимальный балл за ответ'].sum()
        max_points_cat2 = category2_questions['Максимальный балл за ответ'].sum()

        percentage_cat1 = (points_cat1 / max_points_cat1 * 100) if max_points_cat1 > 0 else 0
        percentage_cat2 = (points_cat2 / max_points_cat2 * 100) if max_points_cat2 > 0 else 0

        # Общий процент по всему тесту
        total_max_points = unique_questions['Максимальный балл за ответ'].sum()
        total_points_earned = unique_questions['points_earned'].sum()
        overall_percentage = (total_points_earned / total_max_points * 100) if total_max_points > 0 else 0

        analytics_data.append({
            'ID пользователя': person_id,
            'Табельный номер': employee_number,
            'ФИО': full_name,
            'Номер попытки': attempt_number,

            'Максимальный балл категории 1': max_points_cat1,
            'Набрано баллов категории 1': points_cat1,
            'Процент категории 1 (%)': round(percentage_cat1, 2),

            'Максимальный балл категории 2': max_points_cat2,
            'Набрано баллов категории 2': points_cat2,
            'Процент категории 2 (%)': round(percentage_cat2, 2),

            'Максимальный балл': total_max_points,
            'Набранный балл': total_points_earned,
            'Общий процент (%)': round(overall_percentage, 2),
        })

    analytics_df = pd.DataFrame(analytics_data)

    # Расчёт статистики по тематикам
    topic_grouped = df.groupby(['HRP PersonId', 'HRP ФИО', 'Номер попытки', 'Тематика'])
    for name, group in topic_grouped:
        person_id, full_name, attempt_number, topic = name

        unique_questions = group.drop_duplicates(subset=['Вопрос'])

        # Категории внутри тематики
        cat1_mask = unique_questions['Максимальный балл за ответ'].isin([1, 2])
        cat2_mask = unique_questions['Максимальный балл за ответ'] == 3

        category1_questions = unique_questions[cat1_mask]
        category2_questions = unique_questions[cat2_mask]

        # Подсчёт метрик
        points_cat1 = category1_questions['points_earned'].sum()
        points_cat2 = category2_questions['points_earned'].sum()

        max_points_cat1 = category1_questions['Максимальный балл за ответ'].sum()
        max_points_cat2 = category2_questions['Максимальный балл за ответ'].sum()

        percentage_cat1 = (points_cat1 / max_points_cat1 * 100) if max_points_cat1 > 0 else 0
        percentage_cat2 = (points_cat2 / max_points_cat2 * 100) if max_points_cat2 > 0 else 0

        topic_percentage = ((points_cat1 + points_cat2) / (max_points_cat1 + max_points_cat2) * 100) \
            if (max_points_cat1 + max_points_cat2) > 0 else 0

        analytics_topic_data.append({
            'ID пользователя': person_id,
            'ФИО': full_name,
            'Номер попытки': attempt_number,
            'Тематика': topic,

            'Максимальный балл категории 1': max_points_cat1,
            'Набрано баллов категории 1': points_cat1,
            'Процент категории 1 (%)': round(percentage_cat1, 2),

            'Максимальный балл категории 2': max_points_cat2,
            'Набрано баллов категории 2': points_cat2,
            'Процент категории 2 (%)': round(percentage_cat2, 2),

            'Максимальный балл': max_points_cat1 + max_points_cat2,
            'Набранный балл': points_cat1 + points_cat2,
            'Общий процент (%)': round(topic_percentage, 2),
        })

    analytics_topic_df = pd.DataFrame(analytics_topic_data)

    # Расчёт средних значений и стандартных отклонений по тематикам
    topic_stats = analytics_topic_df.groupby('Тематика').agg(
        avg_percentage=('Общий процент (%)', 'mean'),
        std_percentage=('Общий процент (%)', 'std')
    ).reset_index()

    def determine_expert_level(row):
        if 'Тематика' not in row or topic_stats.empty:
            return 'Не определено', np.nan

        topic_row = topic_stats[topic_stats['Тематика'] == row['Тематика']]
        if topic_row.empty:
            return 'Не определено', np.nan

        avg = topic_row['avg_percentage'].values[0]
        std = topic_row['std_percentage'].values[0]

        if pd.isna(avg) or pd.isna(std):
            return 'Средний', np.nan

        if std == 0:
            return 'Средний', np.nan

        z_score = (row['Общий процент (%)'] - avg) / std

        if z_score > 1.5 and (row['Процент категории 1 (%)'] > 80 or row['Процент категории 2 (%)'] > 80):
            level = 'Продвинутый'
        elif z_score < -2 and row['Процент категории 1 (%)'] < 50 and row['Процент категории 2 (%)'] == 0:
            level = 'Базовый'
        elif -2 <= z_score <= -1.5:
            level = 'Базовый/Средний'
        elif -1.5 < z_score < 1:
            level = 'Средний'
        elif 1 <= z_score <= 1.5:
            level = 'Средний/Продвинутый'
        else:
            level = 'Средний'

        return level, z_score

    # Применяем к тематикам
    analytics_topic_df[['Уровень эксперта', 'Z-оценка']] = analytics_topic_df.apply(
        lambda x: pd.Series(determine_expert_level(x)),
        axis=1
    )

    # Расчёт уровня по всему тесту (без тематик)
    overall_stats = {
        'avg': analytics_df['Общий процент (%)'].mean(),
        'std': analytics_df['Общий процент (%)'].std()
    }

    def determine_overall_level(row):
        if pd.isna(overall_stats['std']) or overall_stats['std'] == 0:
            return 'Средний', np.nan

        z_score = (row['Общий процент (%)'] - overall_stats['avg']) / overall_stats['std']
        if z_score > 1.5 and row['Общий процент (%)'] > 80:
            level = 'Продвинутый'
        elif z_score < -2 and row['Общий процент (%)'] < 50:
            level = 'Базовый'
        elif -2 <= z_score <= -1.5:
            level = 'Базовый/Средний'
        elif -1.5 < z_score < 1:
            level = 'Средний'
        elif 1 <= z_score <= 1.5:
            level = 'Средний/Продвинутый'
        else:
            level = 'Средний'

        return level, z_score

    analytics_df[['Общий уровень эксперта', 'Z-оценка по тесту']] = analytics_df.apply(
        lambda x: pd.Series(determine_overall_level(x)),
        axis=1
    )

    return analytics_df, analytics_topic_df


def save_results(analytics_df, analytics_topic_df, raw_df, output_dir):
    """Сохранение результатов в Excel"""

    original_scores = raw_df[['HRP ФИО', 'Номер попытки', 'Набранный балл в попытке', 'Максимальный балл']].drop_duplicates()
    original_scores.columns = ['ФИО', 'Номер попытки', 'Набранный балл в попытке (оригинал)', 'Максимальный балл (оригинал)']

    # Сводная таблица
    summary_final = pd.merge(
        analytics_df,
        original_scores,
        on=['ФИО', 'Номер попытки'],
        how='left'
    )

    # Путь к выходному файлу
    output_path = os.path.join(output_dir, 'аналитика_тестирования.xlsx')

    with pd.ExcelWriter(output_path) as writer:
        # Лист "Сводная"
        summary_final.to_excel(writer, sheet_name='Сводная', index=False)

        # По тематикам
        if not analytics_topic_df.empty:
            topics = analytics_topic_df['Тематика'].unique()
            for topic in topics:
                topic_df = analytics_topic_df[analytics_topic_df['Тематика'] == topic]
                sheet_name = topic[:31]  # ограничение длины имени листа
                topic_df.to_excel(writer, sheet_name=sheet_name, index=False)

    print(f"Аналитика успешно сохранена: {output_path}")


def main():
    input_dir = input("Введите путь к папке с CSV-файлами: ").strip()
    output_dir = input("Введите путь к папке для сохранения результата: ").strip()

    if not os.path.isdir(input_dir):
        print("Входная директория не существует")
        return

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    try:
        raw_df = load_data(input_dir)
        scored_df = calculate_scores(raw_df)
        analytics_df, analytics_topic_df = generate_analytics(scored_df)
        save_results(analytics_df, analytics_topic_df, raw_df, output_dir)

    except Exception as e:
        print(f"Произошла ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()