Fabula — RolePlay Formatter
===========================

Десктопное приложение для ведения текстовых ролевых игр с ИИ: встроенный
чат DeepSeek, редактор RP-текста с шаблонами, лорбук персонажей, типографика
и горячие клавиши.

Что это
-------

Fabula избавляет от рутины вокруг ролевого чата с языковой моделью.
Вместо того чтобы держать в голове правила сеттинга, помнить, кто во что
одет, и вручную чистить текст перед отправкой, вы ведёте историю в одном
окне:

- **Слева** — чат с DeepSeek (встроенный WebView).
- **В центре** — редактор RP-текста с вкладками, шаблонами, переводчиком
  и типографикой.
- **Справа** — панель персонажей: наряд, возраст по дате мира, быстрое
  переключение активного героя.

Документация организована по четырём разделам:

.. grid:: 2 2 4 4

   .. grid-item-card:: Туториалы
      :link: tutorials/first-run
      :link-type: doc

      Пошаговое знакомство. Начните здесь, если запускаете Fabula впервые.

   .. grid-item-card:: How-to
      :link: how-to/custom-chat
      :link-type: doc

      Рецепты под конкретную задачу: как сделать X.

   .. grid-item-card:: Объяснения
      :link: explanation/architecture
      :link-type: doc

      Устройство Fabula: почему код устроен именно так.

   .. grid-item-card:: Справочник
      :link: reference/api
      :link-type: doc

      Автогенерируемый API: классы, функции, атрибуты.

.. toctree::
   :maxdepth: 2
   :caption: Туториалы
   :hidden:

   tutorials/first-run

.. toctree::
   :maxdepth: 2
   :caption: How-to
   :hidden:

   how-to/custom-chat
   how-to/add-character

.. toctree::
   :maxdepth: 2
   :caption: Объяснения
   :hidden:

   explanation/architecture
   explanation/build-pipeline

.. toctree::
   :maxdepth: 2
   :caption: Справочник
   :hidden:

   reference/api