#include "pages/task_execution/WeldTaskSidebar.h"

#include "pages/task_execution/WeldTaskController.h"
#include "pages/task_execution/WeldTaskModel.h"
#include "ui_WeldTaskSidebar.h"

#include <QApplication>
#include <QComboBox>
#include <QHeaderView>
#include <QKeyEvent>
#include <QMouseEvent>
#include <QPainter>
#include <QStyle>
#include <QStyledItemDelegate>

#include <utility>

namespace newvisi {
namespace {

class CenteredCheckDelegate final : public QStyledItemDelegate
{
public:
    using QStyledItemDelegate::QStyledItemDelegate;

    void paint(QPainter *painter,
               const QStyleOptionViewItem &option,
               const QModelIndex &index) const override
    {
        QStyleOptionViewItem itemOption(option);
        initStyleOption(&itemOption, index);
        const QWidget *widget = itemOption.widget;
        QStyle *style = widget ? widget->style() : QApplication::style();
        const QRect indicatorRect = centeredIndicatorRect(itemOption, style, widget);

        QStyleOptionViewItem backgroundOption(itemOption);
        backgroundOption.features &= ~QStyleOptionViewItem::HasCheckIndicator;
        backgroundOption.state &= ~QStyle::State_HasFocus;
        style->drawControl(QStyle::CE_ItemViewItem,
                           &backgroundOption,
                           painter,
                           widget);

        itemOption.rect = indicatorRect;
        itemOption.state &= ~(QStyle::State_On
                              | QStyle::State_Off
                              | QStyle::State_NoChange
                              | QStyle::State_HasFocus);
        switch (itemOption.checkState) {
        case Qt::Checked: itemOption.state |= QStyle::State_On; break;
        case Qt::PartiallyChecked: itemOption.state |= QStyle::State_NoChange; break;
        case Qt::Unchecked: itemOption.state |= QStyle::State_Off; break;
        }
        style->drawPrimitive(QStyle::PE_IndicatorItemViewItemCheck,
                             &itemOption,
                             painter,
                             widget);
    }

    bool editorEvent(QEvent *event,
                     QAbstractItemModel *model,
                     const QStyleOptionViewItem &option,
                     const QModelIndex &index) override
    {
        if (!model || !(index.flags() & Qt::ItemIsUserCheckable)
            || !(index.flags() & Qt::ItemIsEnabled)) {
            return false;
        }

        bool toggle = false;
        if (event->type() == QEvent::MouseButtonPress
            || event->type() == QEvent::MouseButtonRelease
            || event->type() == QEvent::MouseButtonDblClick) {
            const auto *mouseEvent = static_cast<QMouseEvent *>(event);
            QStyleOptionViewItem itemOption(option);
            initStyleOption(&itemOption, index);
            const QWidget *widget = itemOption.widget;
            QStyle *style = widget ? widget->style() : QApplication::style();
            if (mouseEvent->button() != Qt::LeftButton
                || !centeredIndicatorRect(itemOption, style, widget)
                        .contains(mouseEvent->position().toPoint())) {
                return false;
            }
            if (event->type() == QEvent::MouseButtonPress
                || event->type() == QEvent::MouseButtonDblClick) {
                return true;
            }
            toggle = true;
        } else if (event->type() == QEvent::KeyPress) {
            const auto *keyEvent = static_cast<QKeyEvent *>(event);
            toggle = keyEvent->key() == Qt::Key_Space
                || keyEvent->key() == Qt::Key_Select;
            if (!toggle) return false;
        } else {
            return false;
        }

        const Qt::CheckState current = static_cast<Qt::CheckState>(
            index.data(Qt::CheckStateRole).toInt());
        return model->setData(index,
                              current == Qt::Checked ? Qt::Unchecked : Qt::Checked,
                              Qt::CheckStateRole);
    }

private:
    static QRect centeredIndicatorRect(const QStyleOptionViewItem &option,
                                       QStyle *style,
                                       const QWidget *widget)
    {
        QRect result = style->subElementRect(
            QStyle::SE_ItemViewItemCheckIndicator, &option, widget);
        result.moveCenter(option.rect.center());
        return result;
    }
};

class ProcessNumberDelegate final : public QStyledItemDelegate
{
public:
    using QStyledItemDelegate::QStyledItemDelegate;

    QWidget *createEditor(QWidget *parent,
                          const QStyleOptionViewItem &,
                          const QModelIndex &) const override
    {
        auto *editor = new QComboBox(parent);
        editor->addItems(WeldTaskModel::processOptions());
        return editor;
    }

    void setEditorData(QWidget *editor, const QModelIndex &index) const override
    {
        if (auto *combo = qobject_cast<QComboBox *>(editor)) {
            combo->setCurrentText(index.data(Qt::EditRole).toString());
        }
    }

    void setModelData(QWidget *editor,
                      QAbstractItemModel *model,
                      const QModelIndex &index) const override
    {
        if (auto *combo = qobject_cast<QComboBox *>(editor)) {
            model->setData(index, combo->currentText(), Qt::EditRole);
        }
    }
};

} // namespace

WeldTaskSidebar::WeldTaskSidebar(QString defaultDatasetPath, QWidget *parent)
    : QWidget(parent)
    , ui(new Ui::WeldTaskSidebar)
    , m_model(new WeldTaskModel(this))
    , m_controller(new WeldTaskController(*m_model,
                                          std::move(defaultDatasetPath),
                                          this))
{
    ui->setupUi(this);
    ui->weldTaskTableView->setModel(m_model);
    ui->weldTaskTableView->setItemDelegateForColumn(
        WeldTaskModel::SelectedColumn,
        new CenteredCheckDelegate(ui->weldTaskTableView));
    ui->weldTaskTableView->setItemDelegateForColumn(
        WeldTaskModel::ProcessNumberColumn,
        new ProcessNumberDelegate(ui->weldTaskTableView));

    QHeaderView *header = ui->weldTaskTableView->horizontalHeader();
    header->setSectionResizeMode(WeldTaskModel::SelectedColumn, QHeaderView::Fixed);
    header->setSectionResizeMode(WeldTaskModel::SeamIdColumn, QHeaderView::Fixed);
    header->setSectionResizeMode(WeldTaskModel::ProcessNumberColumn, QHeaderView::Stretch);
    header->setSectionResizeMode(WeldTaskModel::ExecutionStatusColumn, QHeaderView::Fixed);
    ui->weldTaskTableView->setColumnWidth(WeldTaskModel::SelectedColumn, 58);
    ui->weldTaskTableView->setColumnWidth(WeldTaskModel::SeamIdColumn, 70);
    ui->weldTaskTableView->setColumnWidth(WeldTaskModel::ExecutionStatusColumn, 76);

    connect(m_controller, &WeldTaskController::presentationChanged,
            this, &WeldTaskSidebar::updatePresentation);
    connect(m_model, &WeldTaskModel::activeRowChanged,
            ui->weldTaskTableView, &QTableView::selectRow);
    connect(ui->weldTaskTableView, &QTableView::clicked,
            this, [this](const QModelIndex &index) {
                m_controller->selectRow(index.row());
            });
    connect(ui->selectAllTasksButton, &QPushButton::clicked,
            m_controller, &WeldTaskController::toggleAllTasksSelection);
    connect(ui->refreshTaskListButton, &QToolButton::clicked,
            this, [this] { m_controller->reloadTasks(); });
    updatePresentation();
}

WeldTaskSidebar::~WeldTaskSidebar()
{
    delete ui;
}

OperationResult WeldTaskSidebar::loadDefaultTasks()
{
    return m_controller->loadDefaultTasks();
}

OperationResult WeldTaskSidebar::loadWorkpieceTasks(const QString &workpiecePath,
                                                    const QString &seamGroup)
{
    return m_controller->loadWorkpieceTasks(workpiecePath, seamGroup);
}

WeldTaskModel &WeldTaskSidebar::model() noexcept
{
    return *m_model;
}

QString WeldTaskSidebar::workpieceText() const
{
    return ui->currentWorkpieceLineEdit->text();
}

QString WeldTaskSidebar::seamGroupText() const
{
    return ui->currentSeamGroupLineEdit->text();
}

QString WeldTaskSidebar::selectedSummary() const
{
    return ui->selectedSummaryLabel->text();
}

int WeldTaskSidebar::selectedProgress() const
{
    return ui->selectedProgressBar->value();
}

void WeldTaskSidebar::updatePresentation()
{
    ui->currentWorkpieceLineEdit->setText(m_controller->workpieceText());
    ui->currentSeamGroupLineEdit->setText(m_controller->seamGroupText());
    ui->selectedSummaryLabel->setText(m_controller->selectedSummary());
    ui->selectedProgressPercentLabel->setText(m_controller->selectedProgressText());
    ui->selectedProgressBar->setValue(m_controller->selectedProgress());
    ui->selectAllTasksButton->setText(m_controller->selectionToggleText());
    ui->selectAllTasksButton->setEnabled(m_model->rowCount() > 0);
    if (m_model->activeRow() >= 0) {
        ui->weldTaskTableView->selectRow(m_model->activeRow());
    } else {
        ui->weldTaskTableView->clearSelection();
    }
}

} // namespace newvisi
